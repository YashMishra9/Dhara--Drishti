"""Compile PH-07 B0 stack-length scaling telemetry, power-law fits, and figure (`DEL-05`)."""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
from typing import Any, Sequence

import numpy as np


def _sum_non_detail_cpu_sec(stage_metrics_path: Path) -> float | None:
    if not stage_metrics_path.is_file():
        return None
    stages = json.loads(stage_metrics_path.read_text(encoding="utf-8"))
    if not isinstance(stages, list):
        return None
    vals = [
        float(st["cpu_sec"])
        for st in stages
        if st.get("kind") != "detail" and st.get("cpu_sec") is not None
    ]
    return round(sum(vals), 3) if vals else None


def _load_run_point(
    run_dir: Path,
    *,
    label: str,
    n_epochs: int,
    n_pairs: int,
) -> dict[str, Any]:
    summary_path = run_dir / "run_summary.json"
    if not summary_path.is_file():
        candidates = sorted(run_dir.rglob("run_summary.json"), key=lambda p: p.stat().st_mtime)
        if not candidates:
            raise FileNotFoundError(f"Missing run_summary.json under scaling run dir: {run_dir}")
        summary_path = candidates[-1]
        run_dir = summary_path.parent

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    status = str(summary.get("status", "UNKNOWN"))
    if status != "COMPLETED":
        raise RuntimeError(
            f"Scaling run {label} in {run_dir} has status={status!r}, not COMPLETED."
        )

    ledger_path = run_dir / "cost_ledger.csv"
    if not ledger_path.is_file():
        raise FileNotFoundError(f"Missing cost_ledger.csv alongside {summary_path}")
    with ledger_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"Empty cost_ledger.csv in {run_dir}")
    row = rows[0]

    cpu_sec = _sum_non_detail_cpu_sec(run_dir / "stage_metrics.json")
    return {
        "label": label,
        "n_epochs": int(n_epochs),
        "n_pairs": int(n_pairs),
        "run_id": str(summary.get("run_id") or row.get("run_id") or label),
        "config_hash": str(summary.get("config_hash") or row.get("config_hash") or ""),
        "cache_state": str(summary.get("cache_state") or row.get("cache_state") or "unknown"),
        "download_time_sec": round(float(row.get("download_time_sec") or 0.0), 3),
        "compute_wall_sec": round(float(row.get("compute_wall_sec") or 0.0), 3),
        "compute_cpu_sec": cpu_sec,
        "peak_rss_gb": round(float(row.get("peak_rss_gb") or 0.0), 4),
        "peak_scratch_gb": round(float(row.get("peak_scratch_gb") or 0.0), 4),
        "retained_output_gb": round(float(row.get("retained_output_gb") or 0.0), 4),
        "run_dir": str(run_dir),
    }


def _find_planned_run_dir(
    runs_root: Path,
    *,
    n_epochs: int,
    config_hash: str,
) -> Path | None:
    prefix = config_hash[:12] if config_hash else ""
    matches: list[Path] = []
    for sp in runs_root.rglob("run_summary.json"):
        data = json.loads(sp.read_text(encoding="utf-8"))
        c_hash = str(data.get("config_hash") or "")
        if config_hash and c_hash == config_hash:
            matches.append(sp.parent)
        elif prefix and prefix in str(sp.parent):
            matches.append(sp.parent)
    if matches:
        matches.sort(key=lambda p: (p / "run_summary.json").stat().st_mtime)
        return matches[-1]

    for candidate in (runs_root / f"n{n_epochs:02d}", runs_root / f"n{n_epochs}"):
        if candidate.is_dir():
            nested = sorted(
                candidate.rglob("run_summary.json"),
                key=lambda p: p.stat().st_mtime,
            )
            if nested:
                return nested[-1].parent
    return None


def _fit_power_law(points: Sequence[dict[str, Any]]) -> dict[str, Any]:
    warm_pts = [
        p
        for p in points
        if p.get("cache_state") != "cold"
        and float(p.get("compute_wall_sec") or 0.0) > 0.0
        and int(p.get("n_epochs") or 0) > 0
        and int(p.get("n_pairs") or 0) > 0
    ]
    if len(warm_pts) < 3:
        return {}
    ns = np.array([p["n_epochs"] for p in warm_pts], dtype=np.float64)
    es = np.array([p["n_pairs"] for p in warm_pts], dtype=np.float64)
    ws = np.array([p["compute_wall_sec"] for p in warm_pts], dtype=np.float64)
    slope_n, intercept_n = np.polyfit(np.log(ns), np.log(ws), 1)
    slope_e, intercept_e = np.polyfit(np.log(es), np.log(ws), 1)
    return {
        "n_points": len(warm_pts),
        "postcoreg_power_law_vs_epochs": {
            "exponent": round(float(slope_n), 4),
            "coef_sec": round(float(np.exp(intercept_n)), 4),
        },
        "postcoreg_power_law_vs_pairs": {
            "exponent": round(float(slope_e), 4),
            "coef_sec": round(float(np.exp(intercept_e)), 4),
        },
    }


def _render_scaling_figure(points: Sequence[dict[str, Any]], out_path: Path) -> Path | None:
    try:
        os.environ.setdefault("MPLBACKEND", "Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None

    warm_pts = sorted(
        (p for p in points if p.get("cache_state") != "cold"),
        key=lambda p: int(p["n_epochs"]),
    )
    cold_pts = [p for p in points if p.get("cache_state") == "cold"]
    if not warm_pts:
        return None

    xs = [int(p["n_epochs"]) for p in warm_pts]
    ys_min = [float(p["compute_wall_sec"]) / 60.0 for p in warm_pts]
    ys_rss = [float(p["peak_rss_gb"]) for p in warm_pts]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.4), dpi=160)
    ax1.plot(xs, ys_min, marker="o", linewidth=2, label="Warm-coreg post-coreg runtime")
    if cold_pts:
        ax1.scatter(
            [int(p["n_epochs"]) for p in cold_pts],
            [float(p["compute_wall_sec"]) / 60.0 for p in cold_pts],
            marker="^",
            s=85,
            label="Full cold B0 (incl. co-registration)",
        )
    ax1.set_xlabel("Epochs (N)")
    ax1.set_ylabel("Compute Wall Time (min)")
    ax1.set_title("Runtime Scaling vs. Stack Length")
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    ax2.plot(xs, ys_rss, marker="s", linewidth=2, color="tab:orange", label="Peak RSS (GB)")
    ax2.set_xlabel("Epochs (N)")
    ax2.set_ylabel("Peak RSS (GB)")
    ax2.set_title("Peak Memory Footprint vs. Stack Length")
    ax2.grid(True, alpha=0.3)
    ax2.legend()

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def compile_scaling_curve(
    plan_json_path: Path,
    out_dir: Path,
    *,
    runs_root: Path | None = None,
    baseline_warm_dir: Path | None = None,
    baseline_cold_dir: Path | None = None,
    allow_partial: bool = False,
) -> Path:
    """Compile verified PH-07 scaling telemetry, power-law fit, CSV/JSON, and plot."""
    plan_path = Path(plan_json_path).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    runs = list(plan.get("scaling_runs", []))
    if not runs:
        raise ValueError(f"No scaling_runs found in {plan_path}")

    search_root = Path(runs_root).resolve() if runs_root is not None else plan_path.parent
    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    full_n = max(int(r["n_epochs"]) for r in runs)
    points: list[dict[str, Any]] = []

    for item in runs:
        n_ep = int(item["n_epochs"])
        n_pairs = int(item["n_pairs"])
        cfg_hash = str(item.get("config_hash") or "")
        if n_ep == full_n and baseline_warm_dir is not None:
            points.append(
                _load_run_point(
                    Path(baseline_warm_dir).resolve(),
                    label=f"B0-N{n_ep}-postcoreg",
                    n_epochs=n_ep,
                    n_pairs=n_pairs,
                )
            )
            continue

        run_dir = _find_planned_run_dir(search_root, n_epochs=n_ep, config_hash=cfg_hash)
        if run_dir is None:
            if allow_partial:
                continue
            raise FileNotFoundError(
                f"Could not locate completed scaling run for N={n_ep} ({cfg_hash[:12]}) "
                f"under {search_root}"
            )
        points.append(_load_run_point(run_dir, label=f"B0-N{n_ep}", n_epochs=n_ep, n_pairs=n_pairs))

    if baseline_cold_dir is not None:
        full_entry = max(runs, key=lambda r: int(r["n_epochs"]))
        points.append(
            _load_run_point(
                Path(baseline_cold_dir).resolve(),
                label=f"B0-N{int(full_entry['n_epochs'])}-cold",
                n_epochs=int(full_entry["n_epochs"]),
                n_pairs=int(full_entry["n_pairs"]),
            )
        )

    if not points:
        raise RuntimeError("Zero completed scaling runs loaded.")

    fit = _fit_power_law(points)
    fig_path = _render_scaling_figure(points, out_path / "scaling_curve.png")

    csv_path = out_path / "scaling_curve.csv"
    fieldnames = [
        "label",
        "n_epochs",
        "n_pairs",
        "cache_state",
        "download_time_sec",
        "compute_wall_sec",
        "compute_cpu_sec",
        "peak_rss_gb",
        "peak_scratch_gb",
        "retained_output_gb",
        "run_id",
        "config_hash",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for pt in points:
            writer.writerow({k: pt.get(k) for k in fieldnames})

    summary_path = out_path / "scaling_curve_summary.json"
    summary_payload = {
        "schema_version": "1.0",
        "phase": "PH-07",
        "city_id": plan.get("city_id"),
        "experiment_id": plan.get("experiment_id"),
        "scaling_plan_path": str(plan_path),
        "points": points,
        "scaling_fit": fit,
        "figure_path": str(fig_path) if fig_path is not None else None,
        "csv_path": str(csv_path),
    }
    summary_path.write_text(json.dumps(summary_payload, indent=2) + "\n", encoding="utf-8")
    return summary_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scaling_plan", type=Path, help="Path to scaling_plan.json")
    parser.add_argument("out_dir", type=Path, help="Output directory for DEL-05 scaling report")
    parser.add_argument(
        "--runs-root",
        type=Path,
        default=None,
        help="Root directory containing completed scaling run directories (default: plan parent)",
    )
    parser.add_argument(
        "--baseline-warm-dir",
        type=Path,
        default=None,
        help="Optional full-stack warm_coreg B0 run directory",
    )
    parser.add_argument(
        "--baseline-cold-dir",
        type=Path,
        default=None,
        help="Optional full-stack cold B0 run directory (plotted separately)",
    )
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Compile available completed runs without failing on queued counts",
    )
    args = parser.parse_args()

    try:
        summary_path = compile_scaling_curve(
            args.scaling_plan,
            args.out_dir,
            runs_root=args.runs_root,
            baseline_warm_dir=args.baseline_warm_dir,
            baseline_cold_dir=args.baseline_cold_dir,
            allow_partial=args.allow_partial,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))

    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    print(f"Compiled {len(payload['points'])} scaling point(s): {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
