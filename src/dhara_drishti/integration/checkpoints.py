"""INT-1 through INT-4 integration checkpoint verification suite (WS-D)."""

from __future__ import annotations

import importlib
import importlib.util
import json
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

from dhara_drishti.mapping.geotiff import export_deformation_geotiffs, read_geotiff_with_tags
from dhara_drishti.mapping.overlays import overlay_cgwb_groundwater, overlay_nisar_spatial_check
from dhara_drishti.mapping.plots import (
    render_city_deformation_figure,
    render_cost_quality_figure,
    render_multi_city_comparison_grid,
)
from dhara_drishti.mapping.schemas import MappingError

CheckpointStatus = Literal["PASSED", "FAILED", "BLOCKED"]

FORBIDDEN_TRACKED_EXTENSIONS = frozenset(
    {".safe", ".zip", ".tar", ".h5", ".hdf5", ".he5", ".nc", ".tif", ".tiff", ".slc", ".unw", ".cor"}
)
FORBIDDEN_TRACKED_NAMES = frozenset({".env", ".netrc"})

REQUIRED_FOUNDATION_DOCS = (
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "docs/DOC01_PROJECT_DEFINITION.md",
    "docs/DOC02_SYSTEM_ARCHITECTURE.md",
    "docs/DOC03_MODULE_BREAKDOWN.md",
    "docs/DOC04_IMPLEMENTATION_PLAN.md",
    "docs/DATA_AND_RESEARCH.md",
    "docs/EVALUATION_PROTOCOL.md",
    "docs/TEAM_AND_TASKS.md",
    "docs/PROJECT_STATUS.md",
    "docs/DECISION_LOG.md",
)

MODULE_SPECS: dict[str, str] = {
    "MOD-01": "dhara_drishti.config",
    "MOD-02": "dhara_drishti.telemetry.profiler",
    "MOD-03": "dhara_drishti.acquisition.sentinel1",
    "MOD-04": "dhara_drishti.preprocessing.coregister",
    "MOD-05": "dhara_drishti.interferometry",
    "MOD-06": "dhara_drishti.deformation",
    "MOD-07-schemas": "dhara_drishti.orchestrator.schemas",
    "MOD-07-runner": "dhara_drishti.orchestrator.runner",
    "MOD-07-sweep": "dhara_drishti.orchestrator.sweep",
    "MOD-08": "dhara_drishti.evaluation",
    "MOD-09": "dhara_drishti.mapping",
}


@dataclass(frozen=True)
class IntegrationCheckpointReport:
    """Structured result emitted by INT-1..INT-4 verification checkpoints."""

    checkpoint_id: str
    status: CheckpointStatus
    missing_modules: tuple[str, ...] = field(default_factory=tuple)
    checks_passed: tuple[str, ...] = field(default_factory=tuple)
    checks_failed: tuple[str, ...] = field(default_factory=tuple)
    details: dict[str, Any] = field(default_factory=dict)
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "checkpoint_id": self.checkpoint_id,
            "status": self.status,
            "missing_modules": list(self.missing_modules),
            "checks_passed": list(self.checks_passed),
            "checks_failed": list(self.checks_failed),
            "details": self.details,
            "timestamp_utc": self.timestamp_utc,
        }


def inspect_workstream_availability() -> dict[str, bool]:
    """Return availability status of each MOD-01..MOD-09 package/submodule."""
    availability: dict[str, bool] = {}
    for key, dotted in MODULE_SPECS.items():
        try:
            availability[key] = importlib.util.find_spec(dotted) is not None
        except ModuleNotFoundError:
            availability[key] = False
    return availability


def _missing_for(required_keys: Sequence[str]) -> tuple[str, ...]:
    avail = inspect_workstream_availability()
    return tuple(k for k in required_keys if not avail.get(k, False))


def verify_int1_staging(
    *,
    city_config_path: Path | None = None,
    experiment_config_path: Path | None = None,
    work_dir: Path | None = None,
) -> IntegrationCheckpointReport:
    """INT-1 (PH-01..PH-03): Verify MOD-01 config + MOD-02 telemetry + MOD-03 inventory contracts."""
    missing = _missing_for(("MOD-01", "MOD-02", "MOD-03"))
    if missing:
        return IntegrationCheckpointReport(
            checkpoint_id="INT-1",
            status="BLOCKED",
            missing_modules=missing,
            details={"reason": "Waiting on WS-A modules (MOD-01..MOD-03) to merge."},
        )

    passed: list[str] = []
    failed: list[str] = []
    details: dict[str, Any] = {}

    cfg_loader = importlib.import_module("dhara_drishti.config.loader")
    tel_prof = importlib.import_module("dhara_drishti.telemetry.profiler")
    tel_man = importlib.import_module("dhara_drishti.telemetry.manifest")
    acq_s1 = importlib.import_module("dhara_drishti.acquisition.sentinel1")
    acq_man = importlib.import_module("dhara_drishti.acquisition.manifest")

    for fn_name in ("load_run_config", "compute_config_hash"):
        if callable(getattr(cfg_loader, fn_name, None)):
            passed.append(f"MOD-01:{fn_name}")
        else:
            failed.append(f"MOD-01:{fn_name}")

    if callable(getattr(tel_prof, "profile_stage", None)) and callable(
        getattr(tel_man, "hardware_snapshot", None)
    ):
        passed.append("MOD-02:profile_stage+hardware_snapshot")
    else:
        failed.append("MOD-02:profile_stage+hardware_snapshot")

    if callable(getattr(acq_s1, "query_sar_inventory", None)) and callable(
        getattr(acq_man, "load_input_manifest", None)
    ):
        passed.append("MOD-03:query_sar_inventory+load_input_manifest")
    else:
        failed.append("MOD-03:query_sar_inventory+load_input_manifest")

    if city_config_path is not None and experiment_config_path is not None and not failed:
        run_cfg = cfg_loader.load_run_config(Path(city_config_path), Path(experiment_config_path))
        cfg_hash = cfg_loader.compute_config_hash(run_cfg)
        details["config_hash"] = cfg_hash
        passed.append("INT-1:config_load_and_hash")
        if work_dir is not None:
            details["work_dir"] = str(work_dir)

    return IntegrationCheckpointReport(
        checkpoint_id="INT-1",
        status="FAILED" if failed else "PASSED",
        checks_passed=tuple(passed),
        checks_failed=tuple(failed),
        details=details,
    )


def verify_int2_baseline(
    *,
    run_config: Any = None,
    experiment_result: Any = None,
    out_dir: Path | None = None,
) -> IntegrationCheckpointReport:
    """INT-2 (PH-04): Verify MOD-04 -> MOD-05 -> MOD-06 inside MOD-07 B0 runner and MOD-09 export."""
    if experiment_result is None:
        missing = _missing_for(("MOD-04", "MOD-05", "MOD-06", "MOD-07-schemas", "MOD-07-runner"))
        if missing:
            return IntegrationCheckpointReport(
                checkpoint_id="INT-2",
                status="BLOCKED",
                missing_modules=missing,
                details={
                    "reason": "Waiting on upstream MOD-04..MOD-07 B0 runner modules, or pass a pre-built ExperimentRunResult."
                },
            )

    passed: list[str] = []
    failed: list[str] = []
    details: dict[str, Any] = {}

    if experiment_result is None and run_config is not None:
        runner_mod = importlib.import_module("dhara_drishti.orchestrator.runner")
        experiment_result = runner_mod.run_single_experiment(run_config, force_cold_cache=True)
        passed.append("MOD-07:run_single_experiment")

    if experiment_result is not None:
        status_val = getattr(experiment_result, "status", None)
        if status_val != "COMPLETED":
            failed.append(f"MOD-07:status={status_val}")
        else:
            passed.append("MOD-07:status=COMPLETED")
            manifest = getattr(experiment_result, "deformation_manifest", None)
            if manifest is None:
                failed.append("MOD-06:missing_deformation_manifest")
            else:
                passed.append("MOD-06:deformation_manifest_present")
                if out_dir is not None:
                    bundle = export_deformation_geotiffs(manifest, Path(out_dir))
                    details["velocity_geotiff"] = str(bundle.velocity_geotiff)
                    details["valid_pixel_count"] = bundle.valid_pixel_count
                    passed.append("MOD-09:export_deformation_geotiffs")
    else:
        passed.append("MOD-04..MOD-07:contracts_importable")

    return IntegrationCheckpointReport(
        checkpoint_id="INT-2",
        status="FAILED" if failed else "PASSED",
        checks_passed=tuple(passed),
        checks_failed=tuple(failed),
        details=details,
    )


def verify_int3_sweeps_and_gates(
    *,
    eval_results: Sequence[Any] | Any | None = None,
    figure_out_path: Path | None = None,
) -> IntegrationCheckpointReport:
    """INT-3 (PH-06..PH-07): Verify MOD-07 sweep + MOD-08 paired gate results + MOD-09 cost-quality plot."""
    if eval_results is None:
        missing = _missing_for(("MOD-07-sweep", "MOD-08"))
        if missing:
            return IntegrationCheckpointReport(
                checkpoint_id="INT-3",
                status="BLOCKED",
                missing_modules=missing,
                details={
                    "reason": "Waiting on MOD-07 sweep and/or MOD-08 evaluation modules, or pass paired eval_results."
                },
            )
        return IntegrationCheckpointReport(
            checkpoint_id="INT-3",
            status="PASSED",
            checks_passed=("MOD-07-sweep:importable", "MOD-08:importable"),
        )

    passed: list[str] = []
    failed: list[str] = []
    seq = getattr(eval_results, "results", None)
    item_count = len(seq) if seq is not None else len(eval_results)
    details: dict[str, Any] = {"eval_count": item_count}

    target_fig = Path(figure_out_path) if figure_out_path is not None else Path("cost_quality_int3.png")
    try:
        rendered = render_cost_quality_figure(eval_results, target_fig)
        if rendered.exists() and rendered.stat().st_size > 0:
            passed.append("MOD-09:render_cost_quality_figure")
            details["figure_path"] = str(rendered)
        else:
            failed.append("MOD-09:empty_figure")
    except MappingError as exc:
        failed.append(f"MOD-09:paired_metric_contract:{exc}")

    return IntegrationCheckpointReport(
        checkpoint_id="INT-3",
        status="FAILED" if failed else "PASSED",
        checks_passed=tuple(passed),
        checks_failed=tuple(failed),
        details=details,
    )


def check_repository_hygiene(repo_root: Path) -> tuple[list[str], list[str]]:
    """Verify PH-10 release hygiene: required foundation docs exist and zero binary/secret leaks tracked."""
    root = Path(repo_root)
    passed: list[str] = []
    failed: list[str] = []

    for rel in REQUIRED_FOUNDATION_DOCS:
        if (root / rel).exists():
            passed.append(f"doc_present:{rel}")
        else:
            failed.append(f"doc_missing:{rel}")

    tracked_files: list[str] = []
    if (root / ".git").exists():
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            tracked_files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]

    leaks: list[str] = []
    for rel_path in tracked_files:
        p = Path(rel_path)
        if p.name.lower() in FORBIDDEN_TRACKED_NAMES:
            leaks.append(rel_path)
        elif p.suffix.lower() in FORBIDDEN_TRACKED_EXTENSIONS:
            leaks.append(rel_path)
        elif any(part.lower().endswith(".safe") for part in p.parts):
            leaks.append(rel_path)

    if leaks:
        failed.append(f"forbidden_tracked_files:{leaks}")
    else:
        passed.append("git_hygiene:zero_raw_binaries_or_secrets")

    return passed, failed


def verify_int4_multicity_and_release(
    *,
    repo_root: Path,
    city_items: Sequence[Mapping[str, Any]],
    out_dir: Path,
    eval_results: Sequence[Any] | None = None,
    nisar_check_args: Mapping[str, Any] | None = None,
    cgwb_wells: Sequence[Any] | None = None,
) -> IntegrationCheckpointReport:
    """INT-4 (PH-08..PH-10): Verify separate multi-city MOD-09 maps, optional X1/X2, and repo hygiene."""
    if not city_items:
        raise MappingError("INT-4 requires at least one city item.")

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    passed: list[str] = []
    failed: list[str] = []
    details: dict[str, Any] = {"cities": []}

    grid_entries: list[dict[str, Any]] = []
    first_vel_tif: Path | None = None

    for item in city_items:
        product = item["product"]
        city = item.get("city")
        grade = str(item.get("validation_grade", "C"))
        city_id = str(getattr(product, "city_id", None) or (city.get("city_id") if isinstance(city, Mapping) else getattr(city, "city_id", "city")))
        city_dir = out_path / city_id
        bundle = export_deformation_geotiffs(
            product, city_dir, city=city, evaluation_grade=grade
        )
        _, tags, profile = read_geotiff_with_tags(bundle.velocity_geotiff)
        if tags.get("GEOMETRY_MODE") != bundle.geometry or not profile.get("crs"):
            failed.append(f"{city_id}:invalid_geotiff_metadata")
        else:
            passed.append(f"{city_id}:geotiff_exported_crs_epsg_{bundle.crs_epsg}")

        city_fig = render_city_deformation_figure(
            product,
            city_dir / f"{city_id}_deformation.png",
            city=city,
            stage_metrics=item.get("stage_metrics"),
            evaluation_grade=grade,
        )
        if city_fig.exists() and city_fig.stat().st_size > 0:
            passed.append(f"{city_id}:city_figure")

        if first_vel_tif is None:
            first_vel_tif = bundle.velocity_geotiff

        grid_entries.append(
            {
                "city_id": city_id,
                "product": product,
                "validation_grade": grade,
                "rmse_mmyr": item.get("rmse_mmyr"),
                "compute_ratio_vs_b0": item.get("compute_ratio_vs_b0"),
            }
        )
        details["cities"].append(
            {
                "city_id": city_id,
                "crs_epsg": bundle.crs_epsg,
                "coverage_pct": bundle.coverage_pct,
                "retained_output_bytes": bundle.retained_output_bytes,
                "manifest_json": str(bundle.manifest_json),
            }
        )

    grid_fig = render_multi_city_comparison_grid(grid_entries, out_path / "multi_city_comparison.png")
    if grid_fig.exists() and grid_fig.stat().st_size > 0:
        passed.append("multi_city_comparison_grid")
        details["multi_city_grid"] = str(grid_fig)

    if eval_results:
        cq_fig = render_cost_quality_figure(eval_results, out_path / "cost_quality_pareto.png")
        if cq_fig.exists() and cq_fig.stat().st_size > 0:
            passed.append("cost_quality_pareto_figure")
            details["cost_quality_figure"] = str(cq_fig)

    if nisar_check_args is not None and first_vel_tif is not None:
        x1_res = overlay_nisar_spatial_check(
            first_vel_tif,
            Path(nisar_check_args["nisar_raster_path"]),
            out_path / "x1_nisar",
        )
        details["x1_pearson_r"] = x1_res.pearson_r
        passed.append("X1_nisar_overlay")

    if cgwb_wells and first_vel_tif is not None:
        x2_res = overlay_cgwb_groundwater(
            first_vel_tif,
            cgwb_wells,
            out_path / "x2_cgwb",
        )
        details["x2_matched_wells"] = x2_res.matched_count
        passed.append("X2_cgwb_overlay")

    hygiene_ok, hygiene_bad = check_repository_hygiene(repo_root)
    passed.extend(hygiene_ok)
    failed.extend(hygiene_bad)

    report = IntegrationCheckpointReport(
        checkpoint_id="INT-4",
        status="FAILED" if failed else "PASSED",
        checks_passed=tuple(passed),
        checks_failed=tuple(failed),
        details=details,
    )
    (out_path / "int4_report.json").write_text(
        json.dumps(report.to_dict(), indent=2), encoding="utf-8"
    )
    return report

