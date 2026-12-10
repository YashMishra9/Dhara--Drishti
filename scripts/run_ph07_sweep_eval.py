"""Evaluate PH-07 sweep runs and PH-08 multi-city transfer runs against a locked gate.

Reads completed or failed `MOD-07` `runner.py` work directories (containing
`run_summary.json`, `run_config.json`, `cost_ledger.csv`, `stage_metrics.json`,
`hardware_env.json`, and `deformation_artifacts`), enforces `configs/gates/quality_gate.yaml`
is `LOCKED`, runs `evaluate_sweep_batch()`, and emits `comparison_table.csv`,
`gate_verdict.json`, `transfer_matrix.csv`, and per-run YAML records.
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Sequence

import numpy as np
import yaml

from dhara_drishti.evaluation import (
    EvaluationReport,
    GateConfig,
    PublishedHotspotZone,
    evaluate_sweep_batch,
    export_evaluation_report,
    load_gate_config,
    parse_unr_tenv3,
)
from dhara_drishti.evaluation.align import HAS_RASTERIO, rasterio
from dhara_drishti.evaluation.cgwb import (
    _project_wgs84_to_utm,
    build_cgwb_correlation_inputs,
    estimate_cgwb_head_trends,
    parse_cgwb_nwdp_csv,
)


def _read_optional_float(val: Any, default: float = 0.0) -> float:
    if val is None or str(val).strip() == "":
        return default
    return float(val)


def _read_tif(path: Path) -> tuple[np.ndarray, int | None, tuple[float, ...] | None, np.ndarray]:
    if not HAS_RASTERIO or rasterio is None:
        raise RuntimeError(f"Reading GeoTIFF {path} requires rasterio in the active environment.")
    with rasterio.open(path) as src:
        arr = src.read(1).astype(np.float64)
        epsg = src.crs.to_epsg() if src.crs is not None else None
        tf = tuple(src.transform)[:6]
        nodata = src.nodata
        if nodata is not None and not np.isnan(nodata):
            mask = np.isfinite(arr) & (arr != nodata)
        else:
            mask = np.isfinite(arr)
    return arr, epsg, tf, mask


def _load_cost_ledger_namespace(run_dir: Path, run_summary: dict[str, Any]) -> SimpleNamespace:
    ledger_csv = run_dir / "cost_ledger.csv"
    row: dict[str, Any] = {}
    if ledger_csv.is_file():
        with ledger_csv.open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
            if rows:
                row = rows[0]

    stage_wall_sec: dict[str, float] = {}
    compute_wall_from_stages = 0.0
    stage_metrics_path = run_dir / "stage_metrics.json"
    if stage_metrics_path.is_file():
        stages = json.loads(stage_metrics_path.read_text(encoding="utf-8"))
        if isinstance(stages, list):
            for st in stages:
                name = str(st.get("stage_name") or "unknown")
                wall = float(st.get("wall_sec") or 0.0)
                stage_wall_sec[name] = stage_wall_sec.get(name, 0.0) + wall
                if str(st.get("kind", "compute")) in ("compute", "repackaging"):
                    compute_wall_from_stages += wall

    hw_path = run_dir / "hardware_env.json"
    hw = json.loads(hw_path.read_text(encoding="utf-8")) if hw_path.is_file() else {}

    dl_raw = row.get("download_time_sec")
    download_sec = _read_optional_float(dl_raw, 0.0)
    compute_sec = _read_optional_float(row.get("compute_wall_sec"), compute_wall_from_stages)

    return SimpleNamespace(
        download_time_sec=download_sec,
        compute_wall_sec=compute_sec,
        stage_wall_sec=stage_wall_sec,
        peak_rss_gb=_read_optional_float(row.get("peak_rss_gb"), 0.0),
        raw_download_gb=_read_optional_float(row.get("raw_download_gb"), 0.0),
        peak_scratch_gb=_read_optional_float(row.get("peak_scratch_gb"), 0.0),
        retained_output_gb=_read_optional_float(row.get("retained_output_gb"), 0.0),
        cloud_credits_or_cost=_read_optional_float(row.get("cloud_credits_or_cost"), 0.0),
        hardware_snapshot=hw,
    )


def _resolve_artifact_path(base_dir: Path, raw_rel: Any) -> Path:
    candidate = Path(str(raw_rel))
    return candidate if candidate.is_absolute() else (base_dir / candidate).resolve()


def _load_manifest_namespace(
    run_dir: Path, run_summary: dict[str, Any], *, fallback_epsg: int | None
) -> SimpleNamespace | None:
    if str(run_summary.get("status", "")) != "COMPLETED":
        return None
    artifacts = dict(run_summary.get("deformation_artifacts") or {})
    artifact_base = run_dir
    meta: dict[str, Any] = {}
    def_manifest_path = run_dir / "deformation" / "deformation_manifest.json"
    root_manifest_path = run_dir / "deformation_manifest.json"
    if not artifacts and def_manifest_path.is_file():
        meta = json.loads(def_manifest_path.read_text(encoding="utf-8"))
        artifacts = dict(meta.get("artifacts") or meta.get("artifact_paths") or {})
        artifact_base = def_manifest_path.parent
    elif def_manifest_path.is_file():
        meta = json.loads(def_manifest_path.read_text(encoding="utf-8"))
    elif root_manifest_path.is_file():
        meta = json.loads(root_manifest_path.read_text(encoding="utf-8"))

    summary_rel = artifacts.get("summary_json")
    if summary_rel:
        summary_path = _resolve_artifact_path(artifact_base, summary_rel)
        if summary_path.is_file():
            summary_meta = json.loads(summary_path.read_text(encoding="utf-8"))
            if isinstance(summary_meta, dict):
                meta = {**summary_meta, **meta}

    npz_rel = artifacts.get("arrays_npz") or artifacts.get("bundle_npz")
    if npz_rel:
        npz_path = _resolve_artifact_path(artifact_base, npz_rel)
        with np.load(npz_path) as arrays:
            return SimpleNamespace(
                geometry=str(meta.get("geometry", "LOS")),
                units=str(meta.get("units", "mm/yr")),
                crs_epsg=meta.get("crs_epsg") or fallback_epsg,
                transform=tuple(meta["transform"]) if meta.get("transform") else None,
                velocity_los_mmyr=arrays["velocity_los_mmyr"],
                velocity_std_mmyr=arrays["velocity_std_mmyr"]
                if "velocity_std_mmyr" in arrays
                else None,
                temporal_coherence=arrays["temporal_coherence"]
                if "temporal_coherence" in arrays
                else None,
                quality_mask=arrays["quality_mask"] if "quality_mask" in arrays else None,
                artifact_paths={},
            )

    vel_rel = (
        artifacts.get("velocity_los_mmyr_tif")
        or artifacts.get("velocity_tif")
        or artifacts.get("velocity_los_tif")
    )
    if not vel_rel:
        return None
    vel_path = _resolve_artifact_path(artifact_base, vel_rel)
    vel, tif_epsg, tif_tf, vel_mask = _read_tif(vel_path)

    std = None
    std_rel = artifacts.get("velocity_std_mmyr_tif")
    if std_rel:
        std_path = _resolve_artifact_path(artifact_base, std_rel)
        if std_path.is_file():
            std, *_ = _read_tif(std_path)

    coh = None
    coh_rel = artifacts.get("temporal_coherence_tif")
    if coh_rel:
        coh_path = _resolve_artifact_path(artifact_base, coh_rel)
        if coh_path.is_file():
            coh, *_ = _read_tif(coh_path)

    qmask = vel_mask
    q_rel = artifacts.get("quality_mask_tif")
    if q_rel:
        q_path = _resolve_artifact_path(artifact_base, q_rel)
        if q_path.is_file():
            q_arr, *_ = _read_tif(q_path)
            qmask = qmask & np.isfinite(q_arr) & (q_arr > 0.0)

    return SimpleNamespace(
        geometry="LOS",
        units="mm/yr",
        crs_epsg=tif_epsg or fallback_epsg,
        transform=tif_tf,
        velocity_los_mmyr=vel,
        velocity_std_mmyr=std,
        temporal_coherence=coh,
        quality_mask=qmask,
        artifact_paths={},
    )


def _diff_varied_pipeline(baseline_cfg: dict[str, Any], cand_cfg: dict[str, Any]) -> dict[str, Any]:
    b_pipe = dict(baseline_cfg.get("pipeline") or {})
    c_pipe = dict(cand_cfg.get("pipeline") or {})
    return {k: v for k, v in c_pipe.items() if b_pipe.get(k) != v}


def load_run_bundle(
    run_dir: Path,
    *,
    baseline_run_config: dict[str, Any] | None = None,
) -> tuple[SimpleNamespace, dict[str, Any]]:
    """Load an `ExperimentRunResult`-compatible namespace from a `runner.py` work directory."""
    summary_path = run_dir / "run_summary.json"
    if not summary_path.is_file():
        raise FileNotFoundError(f"Missing run_summary.json inside {run_dir}")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    cfg_path = run_dir / "run_config.json"
    run_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    held_constant = dict(summary.get("held_constant") or {})
    fallback_epsg = held_constant.get("utm_epsg")

    varied: dict[str, Any] = dict(summary.get("varied_parameters") or {})
    if not varied and baseline_run_config is not None and run_cfg:
        varied = _diff_varied_pipeline(baseline_run_config, run_cfg)

    manifest = _load_manifest_namespace(run_dir, summary, fallback_epsg=fallback_epsg)
    ledger = _load_cost_ledger_namespace(run_dir, summary)

    run_ns = SimpleNamespace(
        run_id=str(summary.get("run_id") or run_dir.name),
        city_id=str(summary.get("city_id") or ""),
        experiment_id=str(summary.get("experiment_id") or "EXP"),
        config_hash=str(summary.get("config_hash") or ""),
        status=str(summary.get("status") or "FAILED"),
        cache_state=str(summary.get("cache_state") or "cold"),
        cost_ledger=ledger,
        deformation_manifest=manifest,
        held_constant=held_constant,
        varied_parameters=varied,
        failed_stage=summary.get("failed_stage"),
        error_message=summary.get("error_message"),
    )
    return run_ns, run_cfg


def _load_b1_zones_for_city(
    b1_config_path: Path | None, city_id: str, utm_epsg: int
) -> tuple[PublishedHotspotZone, ...]:
    if b1_config_path is None or not b1_config_path.is_file():
        return ()
    raw = yaml.safe_load(b1_config_path.read_text(encoding="utf-8")) or {}
    city_block = (raw.get("cities") or {}).get(city_id) or {}
    zones: list[PublishedHotspotZone] = []
    for entry in city_block.get("zones", []):
        if not bool(entry.get("primary_subsidence_check", True)):
            continue
        utm_raw = entry.get("utm_bbox")
        wgs = entry.get("wgs84_bbox")
        if utm_raw is not None:
            utm_bbox = (float(utm_raw[0]), float(utm_raw[1]), float(utm_raw[2]), float(utm_raw[3]))
        elif wgs is not None and len(wgs) == 4:
            pts = [
                _project_wgs84_to_utm(float(wgs[1]), float(wgs[0]), utm_epsg),
                _project_wgs84_to_utm(float(wgs[1]), float(wgs[2]), utm_epsg),
                _project_wgs84_to_utm(float(wgs[3]), float(wgs[0]), utm_epsg),
                _project_wgs84_to_utm(float(wgs[3]), float(wgs[2]), utm_epsg),
            ]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            utm_bbox = (min(xs), min(ys), max(xs), max(ys))
        else:
            continue
        zones.append(
            PublishedHotspotZone(
                name=str(entry["name"]),
                expected_sign=entry["expected_sign"],
                min_abs_rate_mmyr=float(entry["min_abs_rate_mmyr"]),
                max_abs_rate_mmyr=float(entry["max_abs_rate_mmyr"]),
                citation=str(entry["citation"]),
                utm_bbox=utm_bbox,
            )
        )
    return tuple(zones)


@dataclass(frozen=True)
class CitySweepBatchSpec:
    """City-level sweep bundle specification for PH-07 and PH-08 evaluation."""

    city_id: str
    utm_epsg: int
    aoi_bounds_wsen: tuple[float, float, float, float] | None
    baseline_dir: Path
    candidate_dirs: tuple[Path, ...]
    cgwb_csvs: tuple[Path, ...] = ()
    gnss_tenv3: Path | None = None
    gnss_latlon: tuple[float, float] | None = None


def evaluate_city_sweep(
    spec: CitySweepBatchSpec,
    gate: GateConfig,
    *,
    b1_config_path: Path | None = None,
    out_dir: Path,
) -> EvaluationReport:
    """Evaluate all candidates against baseline for one city cleanly."""
    gate.validate_locked()
    baseline_ns, baseline_cfg = load_run_bundle(spec.baseline_dir)
    cand_ns_list = [
        load_run_bundle(cdir, baseline_run_config=baseline_cfg)[0] for cdir in spec.candidate_dirs
    ]

    b1_zones = _load_b1_zones_for_city(b1_config_path, spec.city_id, spec.utm_epsg)
    well_xy = None
    well_trends = None
    if spec.cgwb_csvs:
        raw_cgwb = parse_cgwb_nwdp_csv(spec.cgwb_csvs, bbox_wsen=spec.aoi_bounds_wsen)
        trends = estimate_cgwb_head_trends(raw_cgwb, utm_epsg=spec.utm_epsg)
        if trends:
            well_xy, well_trends = build_cgwb_correlation_inputs(trends)

    gnss_list = []
    station_xy = None
    if spec.gnss_tenv3 is not None and spec.gnss_tenv3.is_file() and spec.gnss_latlon is not None:
        est = parse_unr_tenv3(spec.gnss_tenv3)
        gnss_list.append(est)
        station_xy = {
            est.station_id: _project_wgs84_to_utm(
                spec.gnss_latlon[0], spec.gnss_latlon[1], spec.utm_epsg
            )
        }

    return evaluate_sweep_batch(
        baseline_ns,
        cand_ns_list,
        gate,
        out_dir,
        b1_zones=b1_zones,
        well_utm_xy=well_xy,
        well_head_trend_mbgl_yr=well_trends,
        gnss_stations=gnss_list,
        station_utm_xy=station_xy,
    )


def evaluate_multicity_transfer(
    specs: Sequence[CitySweepBatchSpec],
    gate: GateConfig,
    *,
    out_dir: Path,
    b1_config_path: Path | None = None,
) -> EvaluationReport:
    """Evaluate per-city sweeps separately and emit combined non-averaged transfer report."""
    gate.validate_locked()
    all_results = []
    out_path = Path(out_dir)
    for spec in specs:
        city_report = evaluate_city_sweep(
            spec,
            gate,
            b1_config_path=b1_config_path,
            out_dir=out_path / "per_city" / spec.city_id,
        )
        all_results.extend(city_report.results)
    return export_evaluation_report(all_results, out_path, gate_config=gate)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate-config", type=Path, default=Path("configs/gates/quality_gate.yaml"))
    parser.add_argument(
        "--city-config", type=Path, required=True, help="City YAML under configs/cities/"
    )
    parser.add_argument("--baseline-dir", type=Path, required=True, help="B0 runner work directory")
    parser.add_argument(
        "--candidate-dirs", type=Path, nargs="+", required=True, help="EXP-* directories"
    )
    parser.add_argument("--output-dir", type=Path, required=True, help="Report output directory")
    parser.add_argument(
        "--b1-config", type=Path, default=Path("configs/evaluation/b1_hotspots.yaml")
    )
    parser.add_argument("--cgwb-csv", type=Path, nargs="*", default=())
    parser.add_argument("--gnss-tenv3", type=Path, default=None)
    parser.add_argument("--gnss-latlon", type=float, nargs=2, default=None, metavar=("LAT", "LON"))
    args = parser.parse_args(argv)

    gate = load_gate_config(args.gate_config)
    gate.validate_locked()
    city_cfg = yaml.safe_load(args.city_config.read_text(encoding="utf-8"))
    bounds = city_cfg.get("aoi_bounds")
    spec = CitySweepBatchSpec(
        city_id=str(city_cfg["city_id"]),
        utm_epsg=int(city_cfg["utm_epsg"]),
        aoi_bounds_wsen=(
            (float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3]))
            if bounds and len(bounds) == 4
            else None
        ),
        baseline_dir=args.baseline_dir,
        candidate_dirs=tuple(args.candidate_dirs),
        cgwb_csvs=tuple(args.cgwb_csv),
        gnss_tenv3=args.gnss_tenv3,
        gnss_latlon=(float(args.gnss_latlon[0]), float(args.gnss_latlon[1]))
        if args.gnss_latlon
        else None,
    )
    evaluate_city_sweep(spec, gate, b1_config_path=args.b1_config, out_dir=args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
