"""Compile per-city MOD-08 evaluation outputs into a DEL-06 multi-city transfer report."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from dhara_drishti.evaluation.gate import (
    CostSummary,
    GateConfig,
    PairedEvaluationResult,
    load_gate_config,
)
from dhara_drishti.evaluation.report import (
    export_evaluation_report,
    paired_result_to_yaml_dict,
)
from dhara_drishti.mapping import render_multi_city_comparison_grid

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))


def _load_city_eval_dicts(source: Path) -> list[dict[str, Any]]:
    """Load MOD-08 run dicts from a `gate_verdict.json`, report dir, or YAML record file."""
    target = Path(source)
    if target.is_dir():
        gv = target / "gate_verdict.json"
        if gv.is_file():
            target = gv
        else:
            recs_dir = target / "evaluation_records"
            yamls = (
                sorted(recs_dir.glob("*.yaml"))
                if recs_dir.is_dir()
                else sorted(target.glob("*.yaml"))
            )
            if not yamls:
                raise FileNotFoundError(
                    f"No gate_verdict.json or YAML records found under {source}"
                )
            return [dict(yaml.safe_load(p.read_text(encoding="utf-8"))) for p in yamls]

    if not target.is_file():
        raise FileNotFoundError(f"Evaluation input not found: {target}")

    if target.suffix.lower() in (".yaml", ".yml"):
        raw = yaml.safe_load(target.read_text(encoding="utf-8"))
    else:
        raw = json.loads(target.read_text(encoding="utf-8"))

    if isinstance(raw, list):
        return [dict(item) for item in raw]
    if isinstance(raw, dict):
        runs = raw.get("runs") or raw.get("results")
        if isinstance(runs, list):
            return [dict(item) for item in runs]
        return [dict(raw)]
    raise ValueError(f"Unsupported evaluation structure in {target}")


def dict_to_paired_result(raw: dict[str, Any]) -> PairedEvaluationResult:
    """Reconstruct a validated `PairedEvaluationResult` from MOD-08 JSON/YAML schema."""
    exp_id = str(raw["experiment_id"])
    verdict = str(raw.get("gate_verdict", "FAIL")).upper()
    is_baseline = bool(raw.get("is_baseline")) or exp_id.upper() == "B0" or verdict == "BASELINE"
    status_raw = str(raw.get("status", "COMPLETED")).upper()
    status = "FAILED" if status_raw == "FAILED" else "COMPLETED"
    grade_raw = str(raw.get("validation_grade", "C")).upper()
    grade = grade_raw if grade_raw in ("A", "B", "C") else "C"

    comp = raw.get("computational_cost") or {}
    qual = raw.get("output_quality_vs_b0") or {}
    indep = raw.get("independent_checks") or {}

    cost = CostSummary(
        download_time_sec=float(comp.get("download_time_sec", 0.0) or 0.0),
        compute_wall_sec=float(comp["compute_wall_sec"]),
        stage_wall_sec={
            str(k): float(v) for k, v in dict(comp.get("stage_wall_sec") or {}).items()
        },
        peak_rss_gb=float(comp.get("peak_rss_gb", 0.0) or 0.0),
        raw_download_gb=float(comp.get("raw_download_gb", 0.0) or 0.0),
        peak_scratch_gb=float(comp.get("peak_scratch_gb", 0.0) or 0.0),
        retained_output_gb=float(comp.get("retained_output_gb", 0.0) or 0.0),
        cloud_credits_or_cost=float(comp.get("cloud_credits_or_cost", 0.0) or 0.0),
        hardware_snapshot=dict(raw.get("hardware_snapshot") or {}),
    )
    return PairedEvaluationResult(
        run_id=str(raw.get("run_id") or f"{raw.get('city_id', 'city')}_{exp_id}"),
        experiment_id=exp_id,
        city_id=str(raw["city_id"]),
        config_hash=str(raw.get("config_hash") or ""),
        baseline_ref_id=str(raw.get("baseline_ref_id") or "B0"),
        is_baseline=is_baseline,
        status=status,
        cache_state=str(raw.get("cache_state") or "cold"),
        resampling_method=str(raw.get("resampling_method") or "block_average"),
        block_spacing_m=float(raw.get("block_spacing_m") or 500.0),
        varied_parameters=dict(raw.get("varied_parameters") or {}),
        held_constant=dict(raw.get("held_constant") or {}),
        cost=cost,
        compute_time_delta_pct=comp.get("compute_time_delta_pct_vs_b0"),
        peak_rss_delta_pct=comp.get("peak_rss_delta_pct_vs_b0"),
        valid_pixel_retention_pct=qual.get("valid_pixel_retention_pct"),
        mask_diff_pct=qual.get("mask_diff_pct"),
        bias_mmyr=qual.get("bias_mmyr"),
        rmse_mmyr=qual.get("rmse_mmyr"),
        mae_mmyr=qual.get("mae_mmyr"),
        spatial_corr_block_pearson=qual.get("spatial_corr_block_pearson"),
        spatial_corr_block_spearman=qual.get("spatial_corr_block_spearman"),
        n_effective_blocks=qual.get("n_effective_blocks"),
        hotspot_precision=qual.get("hotspot_precision"),
        hotspot_recall=qual.get("hotspot_recall"),
        hotspot_f1=qual.get("hotspot_f1"),
        delta_peak_hotspot_mmyr=qual.get("delta_peak_hotspot_mmyr"),
        median_vel_std_mmyr=qual.get("median_vel_std_mmyr"),
        median_temporal_coherence=qual.get("median_temporal_coherence"),
        stable_area_std_mmyr=indep.get("stable_area_std_mmyr"),
        b1_hotspot_overlap_status=str(indep.get("b1_hotspot_overlap_status") or "NOT_CONFIGURED"),
        asc_desc_consistency_r=indep.get("asc_desc_consistency_r"),
        cgwb_correlation_note=str(indep.get("cgwb_correlation_note") or "N/A"),
        gnss_rmse_mmyr=indep.get("gnss_rmse_mmyr"),
        gnss_mae_mmyr=indep.get("gnss_mae_mmyr"),
        validation_grade=grade,
        grade_caveat=str(raw.get("validation_caveat") or ""),
        rule_results={str(k): bool(v) for k, v in dict(raw.get("rule_results") or {}).items()},
        failed_rules=tuple(str(r) for r in (raw.get("failed_rules") or ())),
        gate_verdict=verdict if verdict in ("BASELINE", "PASS", "FAIL") else "FAIL",
        notes=str(raw.get("notes") or ""),
    )


def compile_multicity_transfer(
    eval_sources: list[Path],
    out_dir: Path,
    *,
    gate_config: GateConfig | None = None,
    city_manifests: list[tuple[Path, Path, str]] | None = None,
    comparison_title: str | None = None,
) -> dict[str, Any]:
    """Combine per-city MOD-08 evaluations into DEL-06 artifacts without cross-city averaging."""
    if not eval_sources:
        raise ValueError("At least one --city-eval path is required.")

    results: list[PairedEvaluationResult] = []
    seen_keys: set[tuple[str, str]] = set()
    for src in eval_sources:
        for item in _load_city_eval_dicts(src):
            res = dict_to_paired_result(item)
            key = (res.city_id, res.experiment_id)
            if key in seen_keys:
                raise ValueError(
                    f"Duplicate evaluation entry for city={res.city_id!r}, exp={res.experiment_id!r}."
                )
            seen_keys.add(key)
            results.append(res)

    out_path = Path(out_dir).resolve()
    report = export_evaluation_report(results, out_path, gate_config=gate_config)
    transfer_csv = report.transfer_matrix_path

    per_city: dict[str, dict[str, Any]] = {}
    exp_transfer: dict[str, dict[str, str]] = defaultdict(dict)
    b0_compute_by_city: dict[str, float] = {}
    for r in results:
        city_entry = per_city.setdefault(
            r.city_id,
            {
                "baseline": None,
                "candidates": [],
                "passing_experiments": [],
                "validation_grades": [],
            },
        )
        if r.validation_grade not in city_entry["validation_grades"]:
            city_entry["validation_grades"].append(r.validation_grade)
        rec_summary = {
            "experiment_id": r.experiment_id,
            "run_id": r.run_id,
            "cache_state": r.cache_state,
            "compute_wall_sec": r.cost.compute_wall_sec,
            "compute_time_delta_pct": r.compute_time_delta_pct,
            "rmse_mmyr": r.rmse_mmyr,
            "hotspot_f1": r.hotspot_f1,
            "stable_area_std_mmyr": r.stable_area_std_mmyr,
            "b1_hotspot_overlap_status": r.b1_hotspot_overlap_status,
            "gate_verdict": r.gate_verdict,
            "failed_rules": list(r.failed_rules),
        }
        if r.is_baseline:
            city_entry["baseline"] = rec_summary
            b0_compute_by_city[r.city_id] = float(r.cost.compute_wall_sec)
        else:
            city_entry["candidates"].append(rec_summary)
            exp_transfer[r.experiment_id][r.city_id] = r.gate_verdict
            if r.gate_verdict == "PASS":
                city_entry["passing_experiments"].append(r.experiment_id)

    cross_city_status: dict[str, dict[str, Any]] = {}
    for exp_id, verdicts in sorted(exp_transfer.items()):
        n_pass = sum(1 for v in verdicts.values() if v == "PASS")
        cross_city_status[exp_id] = {
            "city_verdicts": verdicts,
            "cities_tested": len(verdicts),
            "cities_passed": n_pass,
            "transfers_cleanly": n_pass == len(verdicts) and len(verdicts) > 1,
        }

    grid_png: Path | None = None
    if city_manifests:
        if str(REPO_ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from export_map_bundle import load_deformation_product_manifest

        bundles = []
        lookup = {(r.city_id, r.experiment_id): r for r in results}
        for manifest_p, _city_p, grade in city_manifests:
            product = load_deformation_product_manifest(manifest_p)
            cid = str(product.city_id)
            eid = str(product.experiment_id)
            rec = lookup.get((cid, eid))
            b0_wall = b0_compute_by_city.get(cid)
            ratio = (
                round(float(rec.cost.compute_wall_sec) / b0_wall, 4)
                if rec is not None and b0_wall and b0_wall > 0
                else None
            )
            bundles.append(
                {
                    "city_id": cid,
                    "product": product,
                    "validation_grade": grade,
                    "rmse_mmyr": rec.rmse_mmyr if rec is not None else None,
                    "compute_ratio_vs_b0": ratio,
                }
            )
        grid_png = render_multi_city_comparison_grid(
            bundles,
            out_path / "multi_city_comparison.png",
            title=comparison_title,
        )

    summary_payload = {
        "schema_version": "1.0",
        "module_id": "MOD-08",
        "cities_evaluated": sorted(per_city.keys()),
        "no_cross_city_averaging": True,
        "transfer_matrix_csv": str(transfer_csv),
        "gate_verdict_json": str(report.gate_verdict_path),
        "multi_city_comparison_png": str(grid_png) if grid_png is not None else None,
        "per_city": per_city,
        "cross_city_experiment_transfer": cross_city_status,
        "runs": [paired_result_to_yaml_dict(r) for r in results],
    }
    summary_json = out_path / "transfer_summary.json"
    summary_json.write_text(json.dumps(summary_payload, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# DEL-06 Cross-City Transfer Summary",
        "",
        f"- **Cities Evaluated:** {', '.join(sorted(per_city.keys()))}",
        "- **Aggregation Rule:** Metrics are reported strictly per city (`EVALUATION_PROTOCOL.md` Section 7.2; no cross-city averaging).",
        "",
        "| City | Exp ID | Cache | Compute (s) | Delta vs B0 | RMSE_B0 (mm/yr) | Hotspot F1 | Stable Noise (mm/yr) | B1 | Grade | Verdict |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in sorted(
        results, key=lambda item: (item.city_id, not item.is_baseline, item.experiment_id)
    ):
        delta_str = (
            f"{r.compute_time_delta_pct:+.1f}%" if r.compute_time_delta_pct is not None else "N/A"
        )
        rmse_str = f"{r.rmse_mmyr:.3f}" if r.rmse_mmyr is not None else "N/A"
        f1_str = f"{r.hotspot_f1:.4f}" if r.hotspot_f1 is not None else "N/A"
        std_str = f"{r.stable_area_std_mmyr:.3f}" if r.stable_area_std_mmyr is not None else "N/A"
        md_lines.append(
            f"| {r.city_id} | {r.experiment_id} | {r.cache_state} | {r.cost.compute_wall_sec:.1f} | "
            f"{delta_str} | {rmse_str} | {f1_str} | {std_str} | {r.b1_hotspot_overlap_status} | "
            f"{r.validation_grade} | {r.gate_verdict} |"
        )
    summary_md = out_path / "transfer_summary.md"
    summary_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return summary_payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--city-eval",
        action="append",
        type=Path,
        required=True,
        help="Per-city MOD-08 output dir, gate_verdict.json, or evaluation YAML record (repeatable)",
    )
    parser.add_argument(
        "--out-dir", type=Path, required=True, help="Output directory for DEL-06 artifacts"
    )
    parser.add_argument(
        "--gate-config",
        type=Path,
        default=None,
        help="Optional quality_gate.yaml for header metadata in combined gate_verdict.json",
    )
    parser.add_argument(
        "--city-manifest",
        action="append",
        nargs=3,
        metavar=("DEFORMATION_MANIFEST", "CITY_YAML", "GRADE"),
        default=None,
        help="Optional per-city deformation manifest + city.yaml + grade to render multi_city_comparison.png",
    )
    parser.add_argument(
        "--comparison-title",
        default=None,
        help="Optional figure suptitle for multi_city_comparison.png",
    )
    args = parser.parse_args(argv)

    gate_cfg = load_gate_config(args.gate_config) if args.gate_config is not None else None
    manifests = (
        [(Path(m), Path(c), g) for m, c, g in args.city_manifest] if args.city_manifest else None
    )
    payload = compile_multicity_transfer(
        args.city_eval,
        args.out_dir,
        gate_config=gate_cfg,
        city_manifests=manifests,
        comparison_title=args.comparison_title,
    )
    print(
        f"Compiled DEL-06 transfer matrix across {len(payload['cities_evaluated'])} cities: "
        f"{payload['transfer_matrix_csv']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
