"""Validation and public evidence for the single-worker Processing Centre."""

import json
import os
import re
import shutil
from pathlib import Path

import numpy as np

from dhara_drishti.acquisition.manifest import load_input_manifest, sha256_file, verify_inputs
from dhara_drishti.interferometry.ifg import InterferogramError, validate_tops_stack_coreg_dir
from dhara_drishti.interferometry.network import build_pair_network
from dhara_drishti.preprocessing.coregister import unwrapper_available

GIB = 1024**3
MAX_RAM = GIB
MAX_DISK = 256 * 1024**2
MAX_SECONDS = 180
SAFE_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}")
STAGES = {
    "verify_inputs",
    "prepare_and_coregister",
    "build_pair_network",
    "interferometry_and_unwrap",
    "checkpoint_unwrap",
    "restore_unwrap",
    "estimate_deformation",
}
EVENTS = STAGES | {"inversion_velocity", "filtering_unwrapping", "interferogram_coherence"}


def confined(root: Path, relative: str) -> Path:
    if (
        not isinstance(relative, str)
        or not relative
        or any(not SAFE_NAME.fullmatch(part) for part in relative.split("/"))
    ):
        raise ValueError("Expected a relative workspace path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Path outside workspace")
    return path


class StagedInputError(ValueError):
    """Only fixed, path-free messages can be returned to preflight clients."""


def verify_offline(cfg, repo: Path):
    path = cfg.input_manifest
    if not path.is_relative_to(repo) or path.stat().st_size > 1024**2:
        raise ValueError("Invalid input manifest location or size")
    raw = json.loads(path.read_bytes())
    if not isinstance(raw, dict):
        raise ValueError("Expected a JSON manifest")
    if "window_srcwin" in raw and "mode" not in raw:
        raise StagedInputError(
            "A crop receipt is not a processing manifest. Register a staged_coreg stack "
            "with matching radar geometry. Acquisition is disabled."
        )
    mode = raw.get("mode")
    if mode not in ("synthetic", "staged_coreg"):
        raise ValueError(
            "Acquisition plans cannot run as jobs. Supply an offline stack or prepare the synthetic fixture."
        )
    base = (repo / "tmp/processing-inputs").resolve()
    if not base.is_relative_to(repo) or not path.is_relative_to(base):
        raise ValueError("Select inputs under tmp/processing-inputs")
    if not 3 <= len(raw["epochs"]) <= 12 or not 1 <= len(raw["artifacts"]) <= 256:
        raise ValueError("The bounded worker accepts 3 to 12 epochs and up to 256 files")
    paths = [confined(path.parent, row["path"]) for row in raw["artifacts"]]
    if any(not p.is_file() for p in paths) or sum(p.stat().st_size for p in paths) > 16 * 1024**2:
        raise ValueError("Input missing or over 16 MiB")
    if mode == "synthetic":
        cube = confined(path.parent, raw["slc_cube_path"])
        if (
            paths != [cube]
            or cfg.pipeline.unwrapper != "poisson_dct_synthetic"
            or cfg.city.reference_rc is None
        ):
            raise ValueError("Use the synthetic fixture configuration")
        arr = np.load(cube, mmap_mode="r", allow_pickle=False)
        if (
            not isinstance(arr, np.ndarray)
            or arr.ndim != 3
            or arr.shape[0] != len(raw["epochs"])
            or not np.iscomplexobj(arr)
            or max(arr.shape) > 128
            or not np.isfinite(arr).all()
        ):
            raise ValueError("Invalid bounded synthetic SLC cube")
        if any(i >= n for i, n in zip(cfg.city.reference_rc, arr.shape[1:], strict=True)):
            raise ValueError("Reference outside input")
    else:
        coreg = confined(path.parent, raw["coreg_dir"])
        if (
            not coreg.is_dir()
            or any(p.is_symlink() for p in coreg.rglob("*"))
            or {p for p in coreg.rglob("*") if p.is_file()} != set(paths)
        ):
            raise ValueError("Staged stack inventory mismatch")
    inputs = load_input_manifest(path, cfg.city, raw=raw)
    verify_inputs(inputs)
    network = build_pair_network(inputs.epochs, cfg.pipeline)
    if not network.is_connected:
        raise ValueError("Disconnected network")
    if mode == "staged_coreg":
        try:
            validate_tops_stack_coreg_dir(coreg, network)
        except InterferogramError as exc:
            raise StagedInputError(
                "A staged stack requires matching topsStack SLCs, geometry and XML sidecars."
            ) from exc
        if (
            os.name != "posix"
            or cfg.pipeline.unwrapper == "poisson_dct_synthetic"
            or not unwrapper_available(cfg.pipeline.unwrapper)
            or not shutil.which("smallbaselineApp.py")
        ):
            raise StagedInputError(
                "A staged stack requires Linux, the selected unwrapper and MintPy"
            )
    return mode


def run_dir(folder):
    return next(folder.glob("*/*/*/*/run_config.json"), folder / "missing" / "config").parent


def read_json(path):
    return json.loads(path.read_bytes())


def _workspace_bytes(folder):
    size = 0
    for path in folder.rglob("*"):
        try:
            if path.is_file() and not path.is_symlink():
                size += path.stat().st_size
        except FileNotFoundError:
            # The runner atomically publishes temporary files during sampling.
            continue
    return size


def telemetry(folder: Path):
    work = run_dir(folder)
    events = []
    if (source := work / "stage_events.jsonl").is_file():
        for line in source.read_bytes().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue  # Last line may be in flight.
            if row.get("stage") in EVENTS and row.get("event") in (
                "started",
                "failed",
                "completed",
            ):
                events.append({"stage": row["stage"], "event": row["event"]})
    try:
        metrics = (
            read_json(work / "stage_metrics.json") if (work / "stage_metrics.json").exists() else []
        )
        summary = (
            read_json(work / "run_summary.json") if (work / "run_summary.json").exists() else {}
        )
    except ValueError:
        metrics, summary = [], {}
    # Parent MOD-05/06 timings include nested stage samples.
    outer = [m for m in metrics if m["stage_name"] in STAGES]

    def aggregate(key, func):
        values = [m[key] for m in outer if m.get(key) is not None]
        return func(values) if values else None

    rss = aggregate("peak_rss_bytes", max)
    disk = aggregate("peak_disk_bytes", max)
    return {
        "events": events[-32:],
        "stages_completed": [e["stage"] for e in events if e["event"] == "completed"],
        "last_stage": events[-1]["stage"] if events else None,
        "last_stage_status": events[-1]["event"].upper() if events else None,
        "elapsed_wall_sec": aggregate("wall_sec", sum),
        "cpu_sec": aggregate("cpu_sec", sum),
        "peak_rss_gb": rss / 1e9 if rss is not None else None,
        "peak_disk_gb": disk / 1e9 if disk is not None else None,
        "workspace_bytes": _workspace_bytes(folder),
        "cache_state": summary.get("cache_state"),
        "transfer_repackaging_separated": summary.get("transfer_repackaging_separated"),
        "failed_stage": summary.get("failed_stage")
        if summary.get("failed_stage") in STAGES
        else None,
    }


def validate_result(folder, job):
    work = run_dir(folder)
    summary = read_json(work / "run_summary.json")
    if (
        summary["status"] != "COMPLETED"
        or summary["run_id"] != work.name
        or any(
            summary[key] != job[key]
            for key in ("config_hash", "city_id", "experiment_id", "input_sha256", "input_mode")
        )
    ):
        raise ValueError("Worker identity mismatch")
    outputs = summary["deformation_artifacts"]
    if not {"arrays_npz", "summary_json", "manifest_json"} <= outputs.keys():
        raise ValueError("Missing products")
    for name in outputs.values():
        p = confined(work, name)
        if not p.is_file() or not p.stat().st_size:
            raise ValueError("Missing or empty product")
    info = read_json(work / outputs["summary_json"])
    with np.load(work / outputs["arrays_npz"], allow_pickle=False) as z:
        mask = z["quality_mask"].astype(bool)
        velocity = z["velocity_los_mmyr"]
        if not (
            info["config_hash"] == job["config_hash"]
            and info["run_id"] == work.name
            and info["geometry"] == "LOS"
            and info["units"] == "mm/yr"
            and mask.any()
            and velocity.shape == mask.shape
            and np.isfinite(velocity[mask]).all()
            and np.isnan(velocity[~mask]).all()
        ):
            raise ValueError("Inconsistent LOS arrays")
        count = int(mask.sum())
    if info.get("valid_pixel_count", count) != count:
        raise ValueError("Mask count mismatch")
    paths = {
        **outputs,
        "metrics": "stage_metrics.json",
        "summary": "run_summary.json",
        "config": "run_config.json",
        "inputs": "input_manifest.json",
        "hardware": "hardware_env.json",
    }
    artifacts = {
        key: {"file": v, "bytes": (work / v).stat().st_size, "sha256": sha256_file(work / v)}
        for key, v in paths.items()
    }
    return {
        "run_id": work.name,
        "valid_pixels": count,
        "units": "mm/yr",
        "geometry": "LOS",
        "artifacts": artifacts,
    }
