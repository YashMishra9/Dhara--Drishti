"""Analyze MOD-02 telemetry to identify dominant compute bottlenecks and D3 lever targets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _recommend_d3_levers(
    dominant_stage: str, stage_shares: dict[str, float]
) -> list[dict[str, str]]:
    recommendations: list[dict[str, str]] = []
    if dominant_stage in ("filtering_unwrapping", "interferometry_and_unwrap"):
        recommendations.append(
            {
                "lever": "multilook_looks",
                "target": "[18, 6] and [27, 9]",
                "rationale": "Reduces SNAPHU grid cell count by 4x-9x during dominant unwrapping stage.",
            }
        )
        recommendations.append(
            {
                "lever": "pre_unwrap_coherence_min",
                "target": "0.25 and 0.45",
                "rationale": "Masks decorrelated pixels prior to MCF cost-flow optimization.",
            }
        )
        recommendations.append(
            {
                "lever": "network_strategy / max_temporal_days",
                "target": "redundant_k, sparse_long_baseline, 24d/36d",
                "rationale": "Reduces total unwrapped pairs from 230 dense_sbas edges.",
            }
        )
    elif "coreg" in dominant_stage or "tops" in dominant_stage:
        recommendations.append(
            {
                "lever": "staged_coreg warm reuse",
                "target": "MOD-03 staged_coreg_input_manifest.json",
                "rationale": "Eliminates repeated TOPS coregistration overhead across D3 sweeps while preserving compute fairness.",
            }
        )
    if stage_shares.get("inversion_velocity", 0.0) > 10.0:
        recommendations.append(
            {
                "lever": "coherence_weights / min_temporal_coherence",
                "target": "MOD-06 quality masking review",
                "rationale": "SBAS inversion/geocoding contributes noticeable runtime or RAM pressure.",
            }
        )
    if not recommendations:
        recommendations.append(
            {
                "lever": "baseline_profile_review",
                "target": dominant_stage,
                "rationale": "Inspect dominant stage parameters before selecting D3 parameter sweep.",
            }
        )
    return recommendations


def analyze_bottleneck(telemetry_dir: Path, out_json: Path | None = None) -> dict[str, Any]:
    """Summarize compute breakdown, RAM/scratch peaks, and D3 routing from MOD-02 telemetry."""
    consolidated_file = telemetry_dir / "consolidated_summary.json"
    metrics_file = telemetry_dir / "stage_metrics.json"

    if consolidated_file.is_file():
        data = json.loads(consolidated_file.read_text(encoding="utf-8"))
        breakdown = list(data["stage_breakdown"])
        ledger = dict(data["ledger"])
    elif metrics_file.is_file():
        entries = json.loads(metrics_file.read_text(encoding="utf-8"))
        compute_sec = sum(
            float(e.get("wall_sec") or 0.0)
            for e in entries
            if e.get("kind") in ("compute", "repackaging")
        )
        breakdown = [
            {
                "stage_name": e.get("stage_name"),
                "module_id": e.get("module_id"),
                "kind": e.get("kind"),
                "status": e.get("status"),
                "wall_sec": round(float(e.get("wall_sec") or 0.0), 3),
                "compute_share_pct": round(100.0 * float(e.get("wall_sec") or 0.0) / compute_sec, 2)
                if compute_sec > 0.0 and e.get("kind") in ("compute", "repackaging")
                else 0.0,
                "peak_rss_gb": round(e["peak_rss_bytes"] / 1e9, 3)
                if e.get("peak_rss_bytes") is not None
                else None,
                "peak_scratch_gb": round(e["peak_disk_bytes"] / 1e9, 3)
                if e.get("peak_disk_bytes") is not None
                else None,
            }
            for e in entries
        ]
        rss_vals = [b["peak_rss_gb"] for b in breakdown if b["peak_rss_gb"] is not None]
        disk_vals = [b["peak_scratch_gb"] for b in breakdown if b["peak_scratch_gb"] is not None]
        ledger = {
            "compute_wall_sec": compute_sec,
            "download_time_sec": sum(
                float(e.get("wall_sec") or 0.0) for e in entries if e.get("kind") == "download"
            ),
            "peak_rss_gb": max(rss_vals) if rss_vals else None,
            "peak_scratch_gb": max(disk_vals) if disk_vals else None,
        }
    else:
        raise FileNotFoundError(
            f"Expected consolidated_summary.json or stage_metrics.json inside {telemetry_dir}"
        )

    compute_stages = [b for b in breakdown if b.get("kind") in ("compute", "repackaging")]
    if not compute_stages:
        raise ValueError(f"No compute stages found in {telemetry_dir}")

    stage_totals: dict[str, float] = {}
    for row in compute_stages:
        name = str(row["stage_name"])
        stage_totals[name] = stage_totals.get(name, 0.0) + float(row["compute_share_pct"])

    dominant = max(compute_stages, key=lambda b: float(b["wall_sec"]))
    incomplete_stages = [b["stage_name"] for b in compute_stages if b.get("status") != "COMPLETED"]

    report: dict[str, Any] = {
        "schema_version": "1.0",
        "phase": "PH-06",
        "telemetry_dir": str(telemetry_dir),
        "total_compute_wall_sec": round(float(ledger.get("compute_wall_sec") or 0.0), 3),
        "total_compute_hours": round(float(ledger.get("compute_wall_sec") or 0.0) / 3600.0, 3),
        "download_time_sec": ledger.get("download_time_sec"),
        "peak_rss_gb": ledger.get("peak_rss_gb"),
        "peak_scratch_gb": ledger.get("peak_scratch_gb"),
        "dominant_stage": dominant["stage_name"],
        "dominant_share_pct": dominant["compute_share_pct"],
        "dominant_wall_sec": dominant["wall_sec"],
        "incomplete_stages": incomplete_stages,
        "all_compute_stages_complete": len(incomplete_stages) == 0,
        "dec12_gate_locked": False,
        "d3_lever_recommendations": _recommend_d3_levers(str(dominant["stage_name"]), stage_totals),
        "stage_breakdown": breakdown,
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "telemetry_dir", type=Path, help="Directory with consolidated/stage telemetry"
    )
    parser.add_argument("--out-json", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args()

    try:
        report = analyze_bottleneck(args.telemetry_dir, args.out_json)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))

    print(
        f"PH-06 Bottleneck: dominant={report['dominant_stage']} "
        f"({report['dominant_share_pct']}%, {report['dominant_wall_sec']}s) | "
        f"total_compute={report['total_compute_hours']}h | "
        f"peak_rss_gb={report['peak_rss_gb']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
