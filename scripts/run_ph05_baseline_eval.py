"""Execute PH-05 baseline sanity evaluation and PH-06 quality-gate calibration.

Consumes a completed B0 deformation output bundle (DeformationProductManifest JSON
with GeoTIFF or NPZ rasters), CityConfig YAML, B1 published hotspot presets, and
optional MOD-02 cost ledger to run MOD-08 independent checks, reference-point
screening, validation evidence grading (Grade A/B/C), and gate calibration.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from dhara_drishti.evaluation import (
    EvaluationContractError,
    PublishedHotspotZone,
    RasterGrid,
    calibrate_gate_from_baseline,
    compute_baseline_signal_stats,
    determine_validation_grade,
    grid_from_manifest,
    load_b1_hotspot_zones,
    parse_unr_tenv3,
    run_independent_checks,
    screen_reference_point,
    wgs84_to_utm_xy,
)
from dhara_drishti.evaluation.align import HAS_RASTERIO, rasterio


def _read_optional_tif(path_raw: Any) -> np.ndarray | None:
    if not path_raw:
        return None
    tif_path = Path(str(path_raw))
    if not tif_path.is_file() or not HAS_RASTERIO or rasterio is None:
        return None
    with rasterio.open(tif_path) as src:
        return src.read(1).astype(np.float64)


def load_raster_grid_from_bundle(
    manifest_path: Path, *, fallback_epsg: int | None = None
) -> RasterGrid:
    """Load `RasterGrid` from a manifest JSON pointing to GeoTIFFs or an NPZ bundle."""
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise EvaluationContractError(f"Expected JSON object in manifest {manifest_path}.")

    artifact_paths = dict(
        payload.get("artifact_paths")
        or payload.get("artifacts")
        or payload.get("deformation_artifacts")
        or {}
    )
    meta_extra: dict[str, Any] = {}
    summary_raw = artifact_paths.get("summary_json")
    if summary_raw:
        summary_path = Path(str(summary_raw))
        if not summary_path.is_absolute():
            summary_path = (manifest_path.parent / summary_path).resolve()
        if summary_path.is_file():
            loaded_meta = json.loads(summary_path.read_text(encoding="utf-8"))
            if isinstance(loaded_meta, dict):
                meta_extra.update(loaded_meta)
    for def_cand in (
        manifest_path.parent / "deformation" / "deformation_manifest.json",
        manifest_path.parent / "deformation_manifest.json",
    ):
        if def_cand.is_file() and def_cand != manifest_path:
            loaded_def = json.loads(def_cand.read_text(encoding="utf-8"))
            if isinstance(loaded_def, dict):
                meta_extra = {**loaded_def, **meta_extra}
                if not artifact_paths:
                    artifact_paths = dict(
                        loaded_def.get("artifacts") or loaded_def.get("artifact_paths") or {}
                    )
            break

    npz_raw = artifact_paths.get("arrays_npz") or artifact_paths.get("bundle_npz")
    if npz_raw:
        npz_path = Path(str(npz_raw))
        if not npz_path.is_absolute():
            npz_path = (manifest_path.parent / npz_path).resolve()
        with np.load(npz_path) as arrays:
            manifest_dict = {
                **meta_extra,
                **payload,
                "crs_epsg": payload.get("crs_epsg") or meta_extra.get("crs_epsg") or fallback_epsg,
                "transform": payload.get("transform") or meta_extra.get("transform"),
                "velocity_los_mmyr": arrays["velocity_los_mmyr"],
                "velocity_std_mmyr": arrays["velocity_std_mmyr"]
                if "velocity_std_mmyr" in arrays
                else None,
                "temporal_coherence": arrays["temporal_coherence"]
                if "temporal_coherence" in arrays
                else None,
                "quality_mask": arrays["quality_mask"] if "quality_mask" in arrays else None,
            }
            return grid_from_manifest(manifest_dict)

    resolved_artifacts = {}
    for key, val in artifact_paths.items():
        if val is None:
            continue
        candidate = Path(str(val))
        if not candidate.is_absolute():
            candidate = (manifest_path.parent / candidate).resolve()
        resolved_artifacts[key] = str(candidate)

    enriched = {**payload, "artifact_paths": resolved_artifacts}
    if enriched.get("crs_epsg") is None and fallback_epsg is not None:
        enriched["crs_epsg"] = fallback_epsg

    base_grid = grid_from_manifest(enriched)
    std_arr = base_grid.std_err
    if std_arr is None:
        std_arr = _read_optional_tif(resolved_artifacts.get("velocity_std_mmyr_tif"))
    coh_arr = base_grid.temporal_coherence
    if coh_arr is None:
        coh_arr = _read_optional_tif(resolved_artifacts.get("temporal_coherence_tif"))
    mask_arr = base_grid.valid_mask
    qmask_tif = _read_optional_tif(resolved_artifacts.get("quality_mask_tif"))
    if qmask_tif is not None:
        mask_arr = mask_arr & np.isfinite(qmask_tif) & (qmask_tif > 0.0)

    return RasterGrid(
        values=base_grid.values,
        valid_mask=mask_arr,
        crs_epsg=base_grid.crs_epsg,
        transform=base_grid.transform,
        std_err=std_arr,
        temporal_coherence=coh_arr,
        units=base_grid.units,
        geometry=base_grid.geometry,
        metadata=base_grid.metadata,
    )


def build_presumed_stable_mask(
    grid: RasterGrid,
    zones: tuple[PublishedHotspotZone, ...],
    *,
    min_coherence: float = 0.70,
    edge_margin_px: int = 1,
) -> tuple[np.ndarray, str]:
    """Derive presumed-stable mask excluding B1 hotspot boxes and low coherence."""
    rows, cols = grid.shape
    stable = grid.effective_mask.copy()
    note_parts: list[str] = []

    if edge_margin_px > 0 and rows > 2 * edge_margin_px and cols > 2 * edge_margin_px:
        stable[:edge_margin_px, :] = False
        stable[-edge_margin_px:, :] = False
        stable[:, :edge_margin_px] = False
        stable[:, -edge_margin_px:] = False

    if grid.temporal_coherence is not None:
        coh = np.asarray(grid.temporal_coherence, dtype=np.float64)
        stable = stable & np.isfinite(coh) & (coh >= min_coherence)
        note_parts.append(f"temporal_coherence >= {min_coherence:.2f}")
    else:
        note_parts.append("no temporal_coherence raster (used valid interior pixels)")

    a, _, c, _, e, f = grid.transform
    xs = c + (np.arange(cols, dtype=np.float64) + 0.5) * a
    ys = f + (np.arange(rows, dtype=np.float64) + 0.5) * e
    for zone in zones:
        if zone.utm_bbox is None:
            continue
        xmin, ymin, xmax, ymax = zone.utm_bbox
        in_x = (xs >= xmin) & (xs <= xmax)
        in_y = (ys >= ymin) & (ys <= ymax)
        stable = stable & ~np.outer(in_y, in_x)
    note_parts.append(f"excluded {len(zones)} B1 hotspot bbox(es)")

    if int(np.count_nonzero(stable)) < 2:
        raise EvaluationContractError(
            "Derived stable mask contains fewer than 2 valid pixels; supply an explicit mask."
        )
    return stable, "; ".join(note_parts)


def _stage_phase_bucket(stage_name: str, kind: str | None) -> str:
    low = stage_name.lower()
    if kind == "download" or any(tok in low for tok in ("download", "transfer", "acq", "burst")):
        if "fullburst" not in low and "extract_burst" not in low:
            return "download"
    if low.startswith("run_") or "coreg" in low or "tops" in low:
        return "coregistration_topsStack"
    if "network" in low or "interferogram" in low or "coherence" in low:
        return "interferogram_coherence"
    if "unwrap" in low or "filter" in low:
        return "filtering_unwrapping"
    if "deform" in low or "inversion" in low or "mintpy" in low or "velocity" in low:
        return "inversion_velocity_mintpy"
    return "other_compute"


def summarize_cost_ledger_csv(path: Path | None) -> dict[str, Any] | None:
    """Summarize MOD-02 `cost_ledger.csv` keeping download time separate from compute."""
    if path is None or not path.is_file():
        return None
    with path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return None

    # Standard MOD-02 summary ledger format (one row + optional sibling stage_metrics.json)
    if "compute_wall_sec" in rows[0]:
        row = rows[0]
        dl_raw = row.get("download_time_sec")
        download_sec = float(dl_raw) if dl_raw not in (None, "", "None") else 0.0
        compute_sec = float(row.get("compute_wall_sec") or 0.0)
        rss_raw = row.get("peak_rss_gb")
        peak_rss_gb = float(rss_raw) if rss_raw not in (None, "", "None") else 0.0
        stage_walls: dict[str, float] = {}
        bucket_walls: dict[str, float] = {}
        stage_metrics_path = path.parent / "stage_metrics.json"
        if stage_metrics_path.is_file():
            raw_stages = json.loads(stage_metrics_path.read_text(encoding="utf-8"))
            if isinstance(raw_stages, list):
                for st in raw_stages:
                    kind = st.get("kind")
                    # Skip nested `detail` sub-entries (e.g. MintPy inversion inside estimate_deformation)
                    # so stage_share_pct sums cleanly to ~100%.
                    if kind == "detail":
                        continue
                    sname = str(st.get("stage_name") or "unknown")
                    wall = float(st.get("wall_sec") or 0.0)
                    stage_walls[sname] = stage_walls.get(sname, 0.0) + wall
                    bname = _stage_phase_bucket(sname, str(kind) if kind is not None else None)
                    bucket_walls[bname] = bucket_walls.get(bname, 0.0) + wall
        total = download_sec + compute_sec
        stage_pct = {
            k: round((v / total * 100.0) if total > 0.0 else 0.0, 2) for k, v in stage_walls.items()
        }
        bucket_pct = {
            k: round((v / total * 100.0) if total > 0.0 else 0.0, 2)
            for k, v in bucket_walls.items()
        }
        return {
            "rows": len(rows),
            "download_time_sec": round(download_sec, 4),
            "compute_wall_sec": round(compute_sec, 4),
            "peak_rss_gb": round(peak_rss_gb, 4),
            "stage_wall_sec": {k: round(v, 4) for k, v in stage_walls.items()},
            "stage_share_pct": stage_pct,
            "phase_bucket_wall_sec": {k: round(v, 4) for k, v in bucket_walls.items()},
            "phase_bucket_share_pct": bucket_pct,
        }

    download_sec = 0.0
    compute_sec = 0.0
    peak_rss_mb = 0.0
    stage_walls = {}
    for row in rows:
        stage = str(row.get("stage_name") or row.get("stage") or "unknown")
        wall = float(row.get("wall_sec") or 0.0)
        rss = float(row.get("peak_rss_mb") or 0.0)
        stage_walls[stage] = stage_walls.get(stage, 0.0) + wall
        peak_rss_mb = max(peak_rss_mb, rss)
        if "download" in stage.lower() or "transfer" in stage.lower() or "acq" in stage.lower():
            download_sec += wall
        else:
            compute_sec += wall
    total = download_sec + compute_sec
    stage_pct = {
        k: round((v / total * 100.0) if total > 0.0 else 0.0, 2) for k, v in stage_walls.items()
    }
    return {
        "rows": len(rows),
        "download_time_sec": round(download_sec, 4),
        "compute_wall_sec": round(compute_sec, 4),
        "peak_rss_gb": round(peak_rss_mb / 1024.0, 4),
        "stage_wall_sec": {k: round(v, 4) for k, v in stage_walls.items()},
        "stage_share_pct": stage_pct,
    }


def evaluate_baseline_bundle(
    *,
    manifest_path: Path,
    city_config_path: Path,
    b1_config_path: Path,
    output_dir: Path,
    cost_ledger_csv: Path | None = None,
    gnss_tenv3_path: Path | None = None,
    gnss_station_latlon: tuple[float, float] | None = None,
    block_spacing_m: float = 500.0,
    min_coherence: float = 0.70,
    lock_gate_path: Path | None = None,
) -> dict[str, Any]:
    """Run PH-05 checks and PH-06 gate calibration on a B0 bundle."""
    city_cfg = yaml.safe_load(city_config_path.read_text(encoding="utf-8"))
    city_id = str(city_cfg["city_id"])
    utm_epsg = int(city_cfg["utm_epsg"])
    grid = load_raster_grid_from_bundle(manifest_path, fallback_epsg=utm_epsg)

    zones = load_b1_hotspot_zones(
        b1_config_path, city_id, utm_epsg=grid.crs_epsg, primary_only=True
    )
    stable_mask, stable_rule = build_presumed_stable_mask(grid, zones, min_coherence=min_coherence)
    baseline_stats = compute_baseline_signal_stats(grid, stable_mask)

    gnss_list = []
    station_xy: dict[str, tuple[float, float]] | None = None
    if (
        gnss_tenv3_path is not None
        and gnss_tenv3_path.is_file()
        and gnss_station_latlon is not None
    ):
        est = parse_unr_tenv3(gnss_tenv3_path)
        gnss_list.append(est)
        station_xy = {
            est.station_id: wgs84_to_utm_xy(
                gnss_station_latlon[0], gnss_station_latlon[1], grid.crs_epsg
            )
        }

    checks = run_independent_checks(
        grid,
        stable_mask=stable_mask,
        b1_zones=zones,
        gnss_stations=gnss_list,
        station_utm_xy=station_xy,
    )
    grade, caveat = determine_validation_grade(
        checks.gnss_result, checks.asc_desc_result, checks.cgwb_result
    )

    b1_raw = yaml.safe_load(b1_config_path.read_text(encoding="utf-8"))
    city_b1_meta = (b1_raw.get("cities") or {}).get(city_id, {})
    ref_meta = city_b1_meta.get("reference_point") or {}
    ref_latlon = city_cfg.get("reference_latlon") or ref_meta.get("latlon")
    backup_latlon = ref_meta.get("backup_latlon")
    ref_screen = None
    if ref_latlon is not None:
        ref_screen = screen_reference_point(
            grid,
            (float(ref_latlon[0]), float(ref_latlon[1])),
            backup_latlon=(
                (float(backup_latlon[0]), float(backup_latlon[1])) if backup_latlon else None
            ),
            min_temporal_coherence=float(ref_meta.get("min_temporal_coherence", min_coherence)),
            min_edge_margin_px=int(ref_meta.get("min_interior_pixels", 2)),
            sigma_stable_mmyr=baseline_stats.stable_area_std_mmyr,
        )

    gate_cfg = calibrate_gate_from_baseline(baseline_stats, block_spacing_m=block_spacing_m)
    output_dir.mkdir(parents=True, exist_ok=True)
    proposed_gate_path = output_dir / "quality_gate_proposed.yaml"
    gate_payload = {
        "status": gate_cfg.status,
        "min_coverage_pct": gate_cfg.min_coverage_pct,
        "max_rmse_mmyr": round(float(gate_cfg.max_rmse_mmyr or 0.0), 4),
        "max_abs_bias_mmyr": round(float(gate_cfg.max_abs_bias_mmyr or 0.0), 4),
        "min_spatial_r": gate_cfg.min_spatial_r,
        "min_hotspot_f1": gate_cfg.min_hotspot_f1,
        "max_stable_std_mmyr": round(float(gate_cfg.max_stable_std_mmyr or 0.0), 4),
        "max_stable_std_ratio": gate_cfg.max_stable_std_ratio,
        "require_b1_non_fail": gate_cfg.require_b1_non_fail,
        "block_spacing_m": gate_cfg.block_spacing_m,
        "hotspot_threshold_mmyr": round(float(gate_cfg.hotspot_threshold_mmyr), 4),
        "notes": gate_cfg.notes,
    }
    proposed_gate_path.write_text(yaml.safe_dump(gate_payload, sort_keys=False), encoding="utf-8")
    if lock_gate_path is not None:
        lock_gate_path.parent.mkdir(parents=True, exist_ok=True)
        lock_gate_path.write_text(yaml.safe_dump(gate_payload, sort_keys=False), encoding="utf-8")

    cost_summary = summarize_cost_ledger_csv(cost_ledger_csv)
    summary = {
        "city_id": city_id,
        "crs_epsg": grid.crs_epsg,
        "shape": list(grid.shape),
        "valid_pixel_count": int(np.count_nonzero(grid.effective_mask)),
        "stable_mask_rule": stable_rule,
        "stable_area": asdict(checks.stable_area),
        "baseline_signal_stats": {
            k: (v if (v is None or math.isfinite(float(v))) else "inf")
            for k, v in asdict(baseline_stats).items()
        },
        "b1_report": asdict(checks.b1_report),
        "reference_screen": asdict(ref_screen) if ref_screen is not None else None,
        "validation_grade": grade,
        "grade_caveat": caveat,
        "proposed_gate_path": str(proposed_gate_path),
        "gate_thresholds": gate_payload,
        "cost_summary": cost_summary,
    }
    eval_json_path = output_dir / "ph05_baseline_eval.json"
    eval_json_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", type=Path, required=True, help="B0 DeformationProductManifest JSON"
    )
    parser.add_argument(
        "--city-config", type=Path, required=True, help="City YAML under configs/cities/"
    )
    parser.add_argument(
        "--b1-config",
        type=Path,
        default=Path("configs/evaluation/b1_hotspots.yaml"),
        help="B1 published hotspot YAML preset",
    )
    parser.add_argument(
        "--output-dir", type=Path, required=True, help="Output folder for PH-05/06 reports"
    )
    parser.add_argument(
        "--cost-ledger", type=Path, default=None, help="Optional MOD-02 cost_ledger.csv"
    )
    parser.add_argument(
        "--gnss-tenv3", type=Path, default=None, help="Optional overlapping UNR .tenv3"
    )
    parser.add_argument(
        "--station-latlon",
        type=float,
        nargs=2,
        default=None,
        metavar=("LAT", "LON"),
        help="GNSS station WGS84 lat lon",
    )
    parser.add_argument("--block-spacing-m", type=float, default=500.0)
    parser.add_argument("--min-coherence", type=float, default=0.70)
    parser.add_argument(
        "--lock-gate-path",
        type=Path,
        default=None,
        help="Only set during formal PH-06 sign-off to overwrite configs/gates/quality_gate.yaml",
    )
    args = parser.parse_args(argv)
    evaluate_baseline_bundle(
        manifest_path=args.manifest,
        city_config_path=args.city_config,
        b1_config_path=args.b1_config,
        output_dir=args.output_dir,
        cost_ledger_csv=args.cost_ledger,
        gnss_tenv3_path=args.gnss_tenv3,
        gnss_station_latlon=tuple(args.station_latlon) if args.station_latlon else None,
        block_spacing_m=args.block_spacing_m,
        min_coherence=args.min_coherence,
        lock_gate_path=args.lock_gate_path,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
