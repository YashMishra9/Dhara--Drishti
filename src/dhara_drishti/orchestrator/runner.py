"""Run a single configuration through the common baseline and experiment stages."""

from dataclasses import asdict, replace
from pathlib import Path
from uuid import uuid4

from dhara_drishti.acquisition.manifest import load_input_manifest, verify_inputs
from dhara_drishti.config import RunConfig, compute_config_hash
from dhara_drishti.config.loader import _encode
from dhara_drishti.preprocessing.coregister import prepare_and_coregister
from dhara_drishti.telemetry.manifest import hardware_snapshot, write_json, write_telemetry
from dhara_drishti.telemetry.profiler import CostLedger, directory_bytes, profile_stage

from .schemas import ExperimentRunResult


def run_single_experiment(config: RunConfig, force_cold_cache: bool = False) -> ExperimentRunResult:
    """Execute in a fresh workspace and persist diagnostics for stage failures."""
    import json

    if not isinstance(config, RunConfig) or type(force_cold_cache) is not bool:
        raise TypeError("Expected a validated RunConfig and a boolean force_cold_cache")
    config_hash = compute_config_hash(config)
    if config.config_hash is not None and config.config_hash != config_hash:
        raise ValueError("Config hash does not match the supplied configuration")

    city = config.city
    inputs = load_input_manifest(config.input_manifest, city)
    run_id = config.run_id or f"{city.city_id}_{config.experiment_id}_{config_hash[:12]}_{uuid4().hex[:12]}"
    config = replace(config, config_hash=config_hash, run_id=run_id)
    work_dir = config.output_dir / city.city_id / config.experiment_id / config_hash / run_id
    work_dir.mkdir(parents=True, exist_ok=False)

    ledger = CostLedger(run_id, config_hash, hardware_snapshot(work_dir))
    write_json(work_dir / "run_config.json", json.loads(json.dumps(config, default=_encode)))
    write_json(work_dir / "input_manifest.json", json.loads(json.dumps(inputs, default=_encode)))

    stage = "verify_inputs"
    products = None
    failed_stage = error = None
    try:
        with profile_stage(stage, work_dir, ledger, module_id="MOD-03"):
            verify_inputs(inputs)
        stage = "prepare_and_coregister"
        with profile_stage(stage, work_dir, ledger, module_id="MOD-04"):
            stack = prepare_and_coregister(inputs, config, work_dir, ledger)
        stage = "build_pair_network"
        with profile_stage(stage, work_dir, ledger, module_id="MOD-05"):
            from dhara_drishti.interferometry.network import build_pair_network

            network = build_pair_network(stack.epochs, config.pipeline)
        stage = "interferometry_and_unwrap"
        with profile_stage(stage, work_dir, ledger, module_id="MOD-05"):
            from dhara_drishti.interferometry.unwrap import run_interferometry_and_unwrap

            unwrapped = run_interferometry_and_unwrap(stack, network, config, work_dir / "interferometry", ledger)
        stage = "estimate_deformation"
        with profile_stage(stage, work_dir, ledger, module_id="MOD-06"):
            from dhara_drishti.deformation.velocity import estimate_deformation

            products = estimate_deformation(unwrapped, config, work_dir / "deformation", ledger)
    except Exception as exc:
        failed_stage, error = stage, f"{type(exc).__name__}: {exc}"

    ledger.retained_output_gb = directory_bytes(work_dir) / 1e9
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
        run_id, city.city_id, config.experiment_id, config_hash, status, "cold", ledger, products,
        work_dir / "run_summary.json", held_constant, failed_stage, error,
    )
    write_json(result.run_summary_path, {
        "run_id": run_id,
        "city_id": city.city_id,
        "experiment_id": config.experiment_id,
        "config_hash": config_hash,
        "status": status,
        "cache_state": result.cache_state,
        "force_cold_cache": force_cold_cache,
        "input_mode": inputs.mode,
        "random_seed": None,
        "held_constant": held_constant,
        "failed_stage": failed_stage,
        "error_message": error,
        "deformation_artifacts": {
            key: Path(path).relative_to(work_dir).as_posix()
            for key, path in (products.artifact_paths.items() if products is not None else ())
        },
    })
    return result
