"""Run INT-4 multi-city GeoTIFF/figure export, optional X2/X1 checks, and repo hygiene gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dhara_drishti.config.loader import load_city_config
from dhara_drishti.integration.checkpoints import verify_int4_multicity_and_release

REPO_ROOT = Path(__file__).resolve().parents[1]


def _extract_city_eval_hints(
    eval_records: list[dict[str, Any]] | None,
    city_id: str,
    experiment_id: str,
) -> tuple[float | None, float | None]:
    """Match (rmse_mmyr, compute_ratio_vs_b0) for a city product from MOD-08 eval records."""
    if not eval_records:
        return None, None
    b0_compute: float | None = None
    matched_rec: dict[str, Any] | None = None
    for rec in eval_records:
        if not isinstance(rec, dict) or str(rec.get("city_id", "")) != city_id:
            continue
        eid = str(rec.get("experiment_id", ""))
        comp = rec.get("computational_cost") or rec
        cval = comp.get("compute_wall_sec")
        if eid.upper() == "B0" and cval is not None:
            b0_compute = float(cval)
        if eid == experiment_id:
            matched_rec = rec
    if matched_rec is None:
        return None, None
    qual = matched_rec.get("output_quality_vs_b0") or matched_rec
    rmse = qual.get("rmse_mmyr")
    comp = matched_rec.get("computational_cost") or matched_rec
    cval = comp.get("compute_wall_sec")
    ratio = (
        round(float(cval) / b0_compute, 4)
        if b0_compute and b0_compute > 0 and cval is not None
        else None
    )
    return (float(rmse) if rmse is not None else None), ratio


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--city-manifest",
        action="append",
        nargs=3,
        metavar=("DEFORMATION_MANIFEST", "CITY_YAML", "GRADE"),
        required=True,
        help="Repeat per city: MOD-06 deformation_manifest.json, city YAML, validation grade",
    )
    parser.add_argument("--out-dir", type=Path, required=True, help="Output bundle directory")
    parser.add_argument(
        "--eval-json",
        type=Path,
        default=None,
        help="Optional MOD-08 gate_verdict.json or list JSON for Pareto/INT-3 plotting",
    )
    parser.add_argument(
        "--cgwb-wells-json",
        type=Path,
        default=None,
        help="Optional CGWB wells JSON for X2 overlay check",
    )
    parser.add_argument(
        "--nisar-raster",
        type=Path,
        default=None,
        help="Optional NISAR raster path for X1 spatial cross-check",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root to check git hygiene (default: detected repo root)",
    )
    args = parser.parse_args(argv)

    if str(REPO_ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from export_map_bundle import load_cgwb_wells_json, load_deformation_product_manifest

    eval_records = None
    if args.eval_json is not None:
        raw_eval = json.loads(args.eval_json.read_text(encoding="utf-8"))
        eval_records = (
            raw_eval
            if isinstance(raw_eval, list)
            else raw_eval.get("results") or raw_eval.get("runs") or [raw_eval]
        )

    city_items: list[dict[str, Any]] = []
    for manifest_str, city_str, grade in args.city_manifest:
        product = load_deformation_product_manifest(Path(manifest_str))
        city = load_city_config(Path(city_str))
        rmse_hint, ratio_hint = _extract_city_eval_hints(
            eval_records, str(city.city_id), str(product.experiment_id)
        )
        city_items.append(
            {
                "product": product,
                "city": city,
                "validation_grade": grade,
                "rmse_mmyr": rmse_hint,
                "compute_ratio_vs_b0": ratio_hint,
            }
        )

    wells = load_cgwb_wells_json(args.cgwb_wells_json) if args.cgwb_wells_json is not None else None
    nisar_args = (
        {"nisar_raster_path": str(args.nisar_raster)} if args.nisar_raster is not None else None
    )
    rep4 = verify_int4_multicity_and_release(
        repo_root=args.repo_root,
        city_items=city_items,
        out_dir=args.out_dir,
        eval_results=eval_records,
        nisar_check_args=nisar_args,
        cgwb_wells=wells,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.out_dir / "int4_report.json"
    report_path.write_text(json.dumps(rep4.to_dict(), indent=2) + "\n", encoding="utf-8")
    print(f"INT-4 status={rep4.status} report={report_path}")
    return 0 if rep4.status == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
