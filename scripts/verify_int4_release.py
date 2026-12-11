"""Run INT-4 multi-city GeoTIFF/figure export, optional X2/X1 checks, and repo hygiene gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dhara_drishti.config.loader import load_city_config
from dhara_drishti.integration.checkpoints import verify_int4_multicity_and_release
from dhara_drishti.mapping.schemas import CGWBWellObservation

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_wells(wells_path: Path | None) -> list[CGWBWellObservation] | None:
    if wells_path is None:
        return None
    raw_wells = json.loads(wells_path.read_text(encoding="utf-8"))
    if isinstance(raw_wells, dict) and "wells" in raw_wells:
        raw_wells = raw_wells["wells"]
    return [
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
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root to check git hygiene (default: detected repo root)",
    )
    args = parser.parse_args(argv)

    if str(REPO_ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from export_map_bundle import load_deformation_product_manifest

    city_items: list[dict[str, Any]] = []
    for manifest_str, city_str, grade in args.city_manifest:
        product = load_deformation_product_manifest(Path(manifest_str))
        city = load_city_config(Path(city_str))
        city_items.append({"product": product, "city": city, "validation_grade": grade})

    eval_records = None
    if args.eval_json is not None:
        raw_eval = json.loads(args.eval_json.read_text(encoding="utf-8"))
        eval_records = (
            raw_eval
            if isinstance(raw_eval, list)
            else raw_eval.get("results") or raw_eval.get("runs") or [raw_eval]
        )

    wells = _load_wells(args.cgwb_wells_json)
    rep4 = verify_int4_multicity_and_release(
        repo_root=args.repo_root,
        city_items=city_items,
        out_dir=args.out_dir,
        eval_results=eval_records,
        cgwb_wells=wells,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.out_dir / "int4_report.json"
    report_path.write_text(json.dumps(rep4.to_dict(), indent=2) + "\n", encoding="utf-8")
    print(f"INT-4 status={rep4.status} report={report_path}")
    return 0 if rep4.status == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
