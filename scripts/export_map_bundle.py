"""Export MOD-09 GeoTIFFs, publication figures, and INT-2/INT-3 reports from MOD-06 outputs."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np

from dhara_drishti.config.loader import load_city_config
from dhara_drishti.integration.checkpoints import (
    verify_int2_baseline,
    verify_int3_sweeps_and_gates,
)
from dhara_drishti.mapping import (
    CGWBWellObservation,
    export_deformation_geotiffs,
    overlay_cgwb_groundwater,
    render_city_deformation_figure,
    render_cost_quality_figure,
)


def load_deformation_product_manifest(manifest_or_dir: Path) -> SimpleNamespace:
    """Hydrate a MOD-06 `deformation_manifest.json` + `.npz` into a MOD-09 product namespace."""
    target = Path(manifest_or_dir)
    manifest_path = (target / "deformation_manifest.json" if target.is_dir() else target).resolve()
    if not manifest_path.is_file():
        raise FileNotFoundError(f"MOD-06 manifest not found: {manifest_path}")

    work_dir = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = manifest.get("artifacts") or manifest.get("artifact_paths") or {}
    npz_rel = artifacts.get("arrays_npz", "deformation_products.npz")
    npz_path = (work_dir / npz_rel).resolve()
    if not npz_path.is_file():
        raise FileNotFoundError(f"MOD-06 product arrays archive not found: {npz_path}")

    with np.load(npz_path, allow_pickle=False) as arrays:
        vel = np.asarray(arrays["velocity_los_mmyr"], dtype=np.float32)
        vel_std = np.asarray(arrays["velocity_std_mmyr"], dtype=np.float32)
        tcoh = np.asarray(arrays["temporal_coherence"], dtype=np.float32)
        qmask = np.asarray(arrays["quality_mask"], dtype=bool)
        disp = (
            np.asarray(arrays["displacement_los_mm"], dtype=np.float32)
            if "displacement_los_mm" in arrays.files
            else None
        )

    epoch_dates = tuple(date.fromisoformat(str(d)) for d in (manifest.get("epoch_dates") or ()))
    raw_ref_rc = manifest.get("reference_rc")
    ref_rc = (int(raw_ref_rc[0]), int(raw_ref_rc[1])) if raw_ref_rc is not None else (0, 0)
    raw_ref_ll = manifest.get("reference_latlon")
    ref_ll = (float(raw_ref_ll[0]), float(raw_ref_ll[1])) if raw_ref_ll is not None else None
    raw_transform = manifest.get("transform")
    transform = tuple(float(v) for v in raw_transform[:6]) if raw_transform is not None else None

    return SimpleNamespace(
        run_id=str(manifest.get("run_id", "unknown_run")),
        city_id=str(manifest.get("city_id", "unknown_city")),
        experiment_id=str(manifest.get("experiment_id", "B0")),
        config_hash=str(manifest.get("config_hash", "")),
        geometry=str(manifest.get("geometry", "LOS")),
        units=str(manifest.get("units", "mm/yr")),
        epoch_dates=epoch_dates,
        reference_rc=ref_rc,
        reference_latlon=ref_ll,
        velocity_los_mmyr=vel,
        velocity_std_mmyr=vel_std,
        temporal_coherence=tcoh,
        quality_mask=qmask,
        displacement_los_mm=disp,
        crs_epsg=int(manifest["crs_epsg"]) if manifest.get("crs_epsg") is not None else None,
        transform=transform,
        product_dir=work_dir,
        metadata=dict(manifest.get("metadata") or {}),
    )


def _load_stage_metrics(path: Path | None) -> Any:
    if path is None:
        return None
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict) and isinstance(raw.get("stage_breakdown"), list):
        return raw["stage_breakdown"]
    return raw


def export_map_bundle(
    manifest_or_dir: Path,
    out_dir: Path,
    *,
    city_yaml: Path | None = None,
    evaluation_grade: str = "C",
    stage_telemetry_json: Path | None = None,
    eval_json: Path | None = None,
    cgwb_wells_json: Path | None = None,
) -> dict[str, Any]:
    """Run MOD-09 GeoTIFF + figure exports and INT-2/INT-3 verification checks."""
    out_root = Path(out_dir).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    product = load_deformation_product_manifest(manifest_or_dir)
    city = load_city_config(city_yaml) if city_yaml is not None else None
    stage_metrics = _load_stage_metrics(stage_telemetry_json)

    geotiff_dir = out_root / "geotiffs"
    fig_dir = out_root / "figures"
    int_dir = out_root / "integration"
    fig_dir.mkdir(parents=True, exist_ok=True)
    int_dir.mkdir(parents=True, exist_ok=True)

    bundle = export_deformation_geotiffs(
        product,
        geotiff_dir,
        city=city,
        evaluation_grade=evaluation_grade,
    )
    city_fig = render_city_deformation_figure(
        product,
        fig_dir / f"{product.city_id}_{product.experiment_id}_deformation.png",
        city=city,
        stage_metrics=stage_metrics,
        evaluation_grade=evaluation_grade,
    )

    int2_report = verify_int2_baseline(
        experiment_result=SimpleNamespace(
            run_id=product.run_id,
            city_id=product.city_id,
            experiment_id=product.experiment_id,
            status="COMPLETED",
            deformation_manifest=product,
        ),
        out_dir=int_dir / "int2",
    )

    summary: dict[str, Any] = {
        "schema_version": "1.0",
        "module_id": "MOD-09",
        "run_id": product.run_id,
        "city_id": product.city_id,
        "experiment_id": product.experiment_id,
        "crs_epsg": bundle.crs_epsg,
        "geometry": bundle.geometry,
        "units": bundle.units,
        "evaluation_grade": evaluation_grade,
        "valid_pixel_count": bundle.valid_pixel_count,
        "coverage_pct": bundle.coverage_pct,
        "geotiffs": {
            "velocity_geotiff": str(bundle.velocity_geotiff),
            "velocity_std_geotiff": str(bundle.velocity_std_geotiff),
            "quality_mask_geotiff": str(bundle.quality_mask_geotiff),
            "temporal_coherence_geotiff": str(bundle.temporal_coherence_geotiff)
            if bundle.temporal_coherence_geotiff
            else None,
            "manifest_json": str(bundle.manifest_json),
        },
        "city_figure_png": str(city_fig),
        "int2_status": int2_report.status,
    }

    if eval_json is not None:
        raw_eval = json.loads(Path(eval_json).read_text(encoding="utf-8"))
        records = (
            raw_eval
            if isinstance(raw_eval, list)
            else raw_eval.get("results") or raw_eval.get("runs") or [raw_eval]
        )
        pareto_png = render_cost_quality_figure(records, fig_dir / "cost_quality_pareto.png")
        int3_report = verify_int3_sweeps_and_gates(
            eval_results=records,
            figure_out_path=int_dir / "int3" / "cost_quality_pareto.png",
        )
        summary["cost_quality_figure_png"] = str(pareto_png)
        summary["int3_status"] = int3_report.status

    if cgwb_wells_json is not None:
        raw_wells = json.loads(Path(cgwb_wells_json).read_text(encoding="utf-8"))
        if isinstance(raw_wells, dict) and "wells" in raw_wells:
            raw_wells = raw_wells["wells"]
        wells = [
            CGWBWellObservation(
                station_id=str(w.get("station_id") or w.get("well_id") or "unknown"),
                latitude=float(w["latitude"] if "latitude" in w else w["lat"]),
                longitude=float(w["longitude"] if "longitude" in w else w["lon"]),
                trend_mbgl_per_yr=float(
                    w["trend_mbgl_per_yr"]
                    if "trend_mbgl_per_yr" in w
                    else w["groundwater_slope_m_per_yr"]
                ),
                mean_depth_mbgl=(
                    float(w["mean_depth_mbgl"]) if w.get("mean_depth_mbgl") is not None else None
                ),
                observation_span=str(w.get("observation_span") or ""),
                source=str(w.get("source") or "India-WRIS / CGWB"),
            )
            for w in raw_wells
        ]
        x2_res = overlay_cgwb_groundwater(
            bundle.velocity_geotiff,
            wells,
            out_root / "x2_cgwb",
        )
        summary["x2_matched_wells"] = x2_res.matched_count
        summary["x2_summary_json"] = str(x2_res.summary_json)
        summary["x2_figure_png"] = str(x2_res.figure_path) if x2_res.figure_path else None
        summary["x2_pearson_r"] = x2_res.pearson_r
        summary["x2_spearman_rho"] = x2_res.spearman_rho

    summary_path = out_root / "map_bundle_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "deformation_manifest",
        type=Path,
        help="Path to MOD-06 deformation_manifest.json or deformation/ directory",
    )
    parser.add_argument("out_dir", type=Path, help="Output directory for GeoTIFFs and figures")
    parser.add_argument("--city", type=Path, default=None, help="Optional city.yaml configuration")
    parser.add_argument(
        "--evaluation-grade",
        default="C",
        choices=("A", "B", "C", "U"),
        help="Validation grade metadata tag (default: C)",
    )
    parser.add_argument(
        "--stage-telemetry-json",
        type=Path,
        default=None,
        help="Optional MOD-02 consolidated_summary.json or stage_metrics.json",
    )
    parser.add_argument(
        "--eval-json",
        type=Path,
        default=None,
        help="Optional MOD-08 evaluation results JSON for Pareto plotting + INT-3",
    )
    parser.add_argument(
        "--cgwb-wells-json",
        type=Path,
        default=None,
        help="Optional CGWB well observations JSON for X2 overlay",
    )
    args = parser.parse_args()

    try:
        summary = export_map_bundle(
            args.deformation_manifest,
            args.out_dir,
            city_yaml=args.city,
            evaluation_grade=args.evaluation_grade,
            stage_telemetry_json=args.stage_telemetry_json,
            eval_json=args.eval_json,
            cgwb_wells_json=args.cgwb_wells_json,
        )
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))

    print(
        f"Exported MOD-09 bundle: {summary['out_dir'] if 'out_dir' in summary else args.out_dir} "
        f"(EPSG:{summary['crs_epsg']}, {summary['valid_pixel_count']} px, INT-2={summary['int2_status']})"
    )
    return 0 if summary["int2_status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
