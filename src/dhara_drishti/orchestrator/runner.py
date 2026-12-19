"""Run a single configuration through the common baseline and experiment stages."""

import json
import os
import shutil
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from dhara_drishti.acquisition.burst_staging import (
    earthdata_configured,
    load_burst_plan,
    stage_bursts,
)
from dhara_drishti.acquisition.manifest import load_input_manifest, verify_inputs
from dhara_drishti.config import RunConfig, compute_config_hash
from dhara_drishti.config.loader import config_payload
from dhara_drishti.preprocessing.coregister import (
    CoregStackManifest,
    prepare_and_coregister,
    unwrapper_available,
)
from dhara_drishti.preprocessing.tops_stack import expose_isce_environment, run_tops_stack
from dhara_drishti.telemetry.manifest import hardware_snapshot, write_json, write_telemetry
from dhara_drishti.telemetry.profiler import CostLedger, distinct_file_bytes, profile_stage

from .schemas import ExperimentRunResult


def run_single_experiment(
    config: RunConfig,
    force_cold_cache: bool = False,
    *,
    job_input_sha256: str | None = None,
    resume_unwrap: Path | None = None,
) -> ExperimentRunResult:
    """Execute in a fresh workspace and persist diagnostics for stage failures."""
    if not isinstance(config, RunConfig) or type(force_cold_cache) is not bool:
        raise TypeError("Expected a validated RunConfig and a boolean force_cold_cache")
    config_hash = compute_config_hash(config)
    if config.config_hash is not None and config.config_hash != config_hash:
        raise ValueError("Config hash does not match the supplied configuration")

    city = config.city
    source = config.input_manifest.read_bytes()
    if job_input_sha256 and sha256(source).hexdigest() != job_input_sha256:
        raise ValueError("Input manifest changed after preflight")
    raw = json.loads(source)
    if job_input_sha256 and raw.get("mode") not in ("synthetic", "staged_coreg"):
        raise ValueError("Job execution requires verified offline inputs")
    if resume_unwrap and (
        not job_input_sha256 or raw.get("mode") != "synthetic" or force_cold_cache
    ):
        raise ValueError("Only verified warm synthetic checkpoints can resume")
    mode = raw.get("mode")
    inputs = None
    if mode == "asf_tops_stack":
        if config.experiment_id != "B0" or config.pipeline.network_strategy != "dense_sbas":
            raise ValueError(
                "Real pilot execution currently requires B0 and the dense_sbas network"
            )
        if config.pipeline.unwrapper == "poisson_dct_synthetic":
            raise ValueError("Real pilot execution requires a real unwrapper")
    else:
        inputs = load_input_manifest(config.input_manifest, city, raw=raw)
    run_id = (
        config.run_id
        or f"{city.city_id}_{config.experiment_id}_{config_hash[:12]}_{uuid4().hex[:12]}"
    )
    config = replace(config, config_hash=config_hash, run_id=run_id)
    work_dir = config.output_dir / city.city_id / config.experiment_id / config_hash[:12] / run_id
    work_dir.mkdir(parents=True, exist_ok=False)

    safe_root = work_dir.resolve() / "safe"
    if mode == "asf_tops_stack" and raw.get("staged_safe_dir") is not None:
        raw_safe_dir = raw["staged_safe_dir"]
        if not isinstance(raw_safe_dir, str) or not raw_safe_dir.strip():
            raise ValueError("staged_safe_dir must be a non-empty directory path")
        safe_root = (config.input_manifest.parent / raw_safe_dir).resolve()

    ledger = CostLedger(
        run_id,
        config_hash,
        hardware_snapshot(work_dir),
        event_path=work_dir / "stage_events.jsonl",
        raw_dir=safe_root,
        scratch_dirs=(work_dir / "tops_stack", work_dir / "interferometry"),
        retained_dir=work_dir / "deformation",
    )
    write_json(work_dir / "run_config.json", config_payload(config))
    write_json(
        work_dir / "input_manifest.json",
        raw if inputs is None else json.loads(json.dumps(asdict(inputs), default=str)),
    )

    stage = "verify_inputs"
    products = None
    artifacts = {}
    failed_stage = error = None
    try:
        if mode == "asf_tops_stack":
            stage = "pilot_preflight"
            with profile_stage(stage, work_dir, ledger, module_id="MOD-03"):
                expose_isce_environment()
                missing = []
                if raw.get("staged_safe_dir") is not None and not safe_root.is_dir():
                    missing.append(f"staged_safe_dir ({safe_root})")
                if not earthdata_configured() and (
                    raw.get("staged_safe_dir") is None or not safe_root.is_dir()
                ):
                    missing.append("Earthdata username/password or ~/.netrc")
                if os.name != "posix":
                    missing.append("Linux/WSL2 runtime")
                missing.extend(
                    tool
                    for tool in (
                        "burst2safe",
                        "stackSentinel.py",
                        "bash",
                        "smallbaselineApp.py",
                    )
                    if not shutil.which(tool)
                )
                if not unwrapper_available(config.pipeline.unwrapper):
                    missing.append(config.pipeline.unwrapper)
                plan = load_burst_plan(raw, config.input_manifest, city)
                if len(plan.groups[0]) > 1 and not shutil.which("looks.py"):
                    missing.append("looks.py")
                if missing:
                    raise RuntimeError("Missing pilot prerequisites: " + ", ".join(missing))
                write_json(
                    work_dir / "resolved_burst_plan.json",
                    json.loads(json.dumps(asdict(plan), default=str)),
                )
            stage = "stage_asf_bursts"
            staged = stage_bursts(plan, city, safe_root, ledger)
            stage = "prepare_and_coregister"
            with profile_stage(stage, work_dir, ledger, module_id="MOD-04"):
                coreg = work_dir.resolve() / "tops_stack"
                epochs = run_tops_stack(staged.plan, city, staged.safe_root, coreg)
                stack = CoregStackManifest(epochs, None, None, coreg)
        else:
            with profile_stage(stage, work_dir, ledger, module_id="MOD-03"):
                if inputs.mode == "staged_coreg" and force_cold_cache:
                    raise ValueError(
                        "Cold execution requires raw inputs; this manifest supplies a coregistered stack"
                    )
                verify_inputs(inputs)
                if inputs.mode == "staged_coreg":
                    declared = {item.path for item in inputs.artifacts}
                    entries = list(inputs.coreg_dir.rglob("*"))
                    files = {path for path in entries if path.is_file()}
                    if any(path.is_symlink() for path in entries) or files != declared:
                        raise ValueError(
                            "Warm coregistration requires every cache file to be declared and checksummed"
                        )
                    ledger.record_verified_coreg(inputs.coreg_dir)
            stage = "prepare_and_coregister"
            with profile_stage(stage, work_dir, ledger, module_id="MOD-04"):
                expose_isce_environment()
                stack = prepare_and_coregister(inputs, config, work_dir, ledger)
        stage = "build_pair_network"
        with profile_stage(stage, work_dir, ledger, module_id="MOD-05"):
            from dhara_drishti.interferometry.network import build_pair_network

            network = build_pair_network(stack.epochs, config.pipeline)
        if resume_unwrap:
            from .unwrap_checkpoint import restore_stack

            stage = "restore_unwrap"
            with profile_stage(stage, work_dir, ledger, module_id="MOD-05"):
                unwrapped = restore_stack(resume_unwrap, config, network, job_input_sha256)
        else:
            stage = "interferometry_and_unwrap"
            with profile_stage(stage, work_dir, ledger, module_id="MOD-05"):
                from dhara_drishti.interferometry.unwrap import run_interferometry_and_unwrap

                unwrapped = run_interferometry_and_unwrap(
                    stack, network, config, work_dir / "interferometry", ledger
                )
            if job_input_sha256 and mode == "synthetic":
                from .unwrap_checkpoint import checkpoint_stack

                stage = "checkpoint_unwrap"
                with profile_stage(stage, work_dir, ledger, module_id="MOD-07"):
                    checkpoint_stack(work_dir, unwrapped, config_hash, job_input_sha256)
        stage = "estimate_deformation"
        with profile_stage(stage, work_dir, ledger, module_id="MOD-06"):
            from dhara_drishti.deformation.velocity import estimate_deformation

            manifest = estimate_deformation(unwrapped, config, work_dir / "deformation", ledger)
            artifacts = {
                key: Path(path).resolve().relative_to(work_dir.resolve()).as_posix()
                for key, path in manifest.artifact_paths.items()
            }
            if mode == "asf_tops_stack" and (
                not artifacts
                or any(not (work_dir / path).is_file() for path in artifacts.values())
                or manifest.geometry != "LOS"
                or manifest.units != "mm/yr"
                or manifest.crs_epsg != city.utm_epsg
                or manifest.transform is None
            ):
                raise ValueError(
                    "Real B0 requires geocoded LOS products in mm/yr and verified local artifact paths"
                )
            ledger.retained_output_gb = (
                distinct_file_bytes(work_dir / path for path in artifacts.values()) / 1e9
            )
            products = manifest
    except Exception as exc:
        failed_stage, error = stage, f"{type(exc).__name__}: {exc}"

    write_telemetry(work_dir, ledger)
    held_constant = {
        "relative_orbit": city.relative_orbit,
        "direction": city.direction,
        "date_range": (city.start_date.isoformat(), city.end_date.isoformat()),
        "aoi_bounds": city.aoi_bounds,
        "reference_point_latlon": city.reference_latlon,
        "utm_epsg": city.utm_epsg,
    }
    status = "FAILED" if failed_stage else "COMPLETED"
    result = ExperimentRunResult(
        run_id,
        city.city_id,
        config.experiment_id,
        config_hash,
        status,
        ledger.cache_state,
        ledger,
        products,
        work_dir / "run_summary.json",
        held_constant,
        failed_stage,
        error,
    )
    write_json(
        result.run_summary_path,
        {
            "run_id": run_id,
            "city_id": city.city_id,
            "experiment_id": config.experiment_id,
            "config_hash": config_hash,
            "status": status,
            "cache_state": result.cache_state,
            "verified_coreg_source": ledger.verified_coreg_source,
            "transfer_repackaging_separated": ledger.transfer_repackaging_separated,
            "force_cold_cache": force_cold_cache,
            "input_mode": mode,
            "input_sha256": sha256(source).hexdigest(),
            "resumed_checkpoint": resume_unwrap.name if resume_unwrap else None,
            "random_seed": None,
            "held_constant": held_constant,
            "failed_stage": failed_stage,
            "error_message": error,
            "deformation_artifacts": artifacts if products is not None else {},
        },
    )
    return result
