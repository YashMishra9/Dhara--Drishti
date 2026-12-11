"""Publication-grade CPU-only matplotlib visualizations for MOD-09 (mapping)."""

from __future__ import annotations

import importlib.util
import logging
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from dhara_drishti.mapping.schemas import (
    MappingError,
    NormalizedEvalRecord,
    ensure_writable_mplconfigdir,
    extract_field,
    format_iso_date,
    get_validation_disclaimer,
    mapping_stage_profiler,
    normalize_eval_record,
)

LOGGER = logging.getLogger("dhara_drishti.mapping.plots")
HAS_MATPLOTLIB = importlib.util.find_spec("matplotlib") is not None


def _load_plt():
    if not HAS_MATPLOTLIB:
        raise MappingError(
            "MOD-09 figure rendering requires 'matplotlib'. Install matplotlib in your environment."
        )
    ensure_writable_mplconfigdir()
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm

    return plt, TwoSlopeNorm


def compute_pareto_frontier_ids(records: Sequence[NormalizedEvalRecord]) -> set[str]:
    """Identify non-dominated experiment IDs in `(compute_wall_sec, rmse_mmyr)` space."""
    finite_records = [
        r for r in records if np.isfinite(r.rmse_mmyr) and np.isfinite(r.compute_wall_sec)
    ]
    pareto_ids: set[str] = set()
    for i, cand in enumerate(finite_records):
        dominated = False
        for j, other in enumerate(finite_records):
            if i == j:
                continue
            no_worse = (
                other.compute_wall_sec <= cand.compute_wall_sec
                and other.rmse_mmyr <= cand.rmse_mmyr
            )
            strictly_better = (
                other.compute_wall_sec < cand.compute_wall_sec or other.rmse_mmyr < cand.rmse_mmyr
            )
            if no_worse and strictly_better:
                dominated = True
                break
        if not dominated:
            pareto_ids.add(cand.experiment_id)
    return pareto_ids


def render_cost_quality_figure(
    eval_results: Sequence[Any] | Any,
    out_path: Path,
    *,
    title: str | None = None,
    ledger: Any = None,
) -> Path:
    """Render paired Cost-vs-Quality Pareto and stage/compute bar chart (`PNG` or `PDF`).

    Accepts either a sequence of `PairedEvaluationResult`/dicts or a MOD-08 `EvaluationReport`.
    Enforces `EVALUATION_PROTOCOL.md` non-negotiable rule: computational cost is always
    visualized directly beside paired output-quality metrics (`RMSE_B0`, `Coverage %`,
    and `Gate Verdict`), keeping download time visually separate from compute time.
    """
    items = extract_field(eval_results, "results", None)
    seq = list(items) if items is not None else list(eval_results)
    if not seq:
        raise MappingError("Cannot render cost-quality figure from empty eval_results.")

    records = [normalize_eval_record(item) for item in seq]
    pareto_ids = compute_pareto_frontier_ids(records)

    target_path = Path(out_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    with mapping_stage_profiler("mapping_cost_quality_plot", target_path.parent, ledger):
        plt, _ = _load_plt()
        fig, (ax_pareto, ax_bar) = plt.subplots(1, 2, figsize=(13.5, 5.6), constrained_layout=True)

        verdict_styles = {
            "BASELINE": ("#1d3557", "*", 170, "Baseline (B0)"),
            "PASS": ("#2a9d8f", "o", 95, "Gate PASS"),
            "FAIL": ("#d62828", "X", 105, "Gate FAIL"),
        }

        seen_labels: set[str] = set()
        for rec in records:
            if not np.isfinite(rec.rmse_mmyr):
                continue
            color, marker, size, label = verdict_styles.get(
                rec.gate_verdict, ("#6c757d", "s", 85, rec.gate_verdict)
            )
            legend_label = label if label not in seen_labels else None
            if legend_label:
                seen_labels.add(label)

            edge = "#111111" if rec.cache_state == "cold" else "#f4a261"
            ax_pareto.scatter(
                rec.compute_wall_sec,
                rec.rmse_mmyr,
                c=color,
                marker=marker,
                s=size,
                edgecolors=edge,
                linewidths=1.4,
                label=legend_label,
                zorder=4,
            )
            ax_pareto.annotate(
                f"{rec.experiment_id} ({rec.valid_pixel_retention_pct:.0f}% cov)",
                (rec.compute_wall_sec, rec.rmse_mmyr),
                textcoords="offset points",
                xytext=(6, 6),
                fontsize=8,
                color="#222222",
            )

        pareto_pts = sorted(
            [r for r in records if r.experiment_id in pareto_ids],
            key=lambda r: (r.compute_wall_sec, r.rmse_mmyr),
        )
        if len(pareto_pts) >= 2:
            ax_pareto.plot(
                [p.compute_wall_sec for p in pareto_pts],
                [p.rmse_mmyr for p in pareto_pts],
                linestyle="--",
                color="#457b9d",
                linewidth=1.5,
                label="Pareto frontier",
                zorder=3,
            )

        ax_pareto.set_xlabel("Local Compute Wall-Clock Time (s) [excl. download]")
        ax_pareto.set_ylabel("RMSE vs B0 (mm/yr LOS)")
        ax_pareto.set_title("Cost vs. Quality Trade-off (Pareto Frontier)")
        ax_pareto.grid(True, linestyle=":", alpha=0.55)
        ax_pareto.legend(loc="best", fontsize=8, frameon=True)

        y_pos = np.arange(len(records))
        compute_vals = [r.compute_wall_sec for r in records]
        download_vals = [r.download_time_sec for r in records]
        bar_colors = [
            verdict_styles.get(r.gate_verdict, ("#6c757d", "s", 85, ""))[0] for r in records
        ]

        ax_bar.barh(
            y_pos,
            compute_vals,
            color=bar_colors,
            alpha=0.88,
            label="Local compute (s)",
        )
        if any(d > 0.0 for d in download_vals):
            ax_bar.barh(
                y_pos,
                download_vals,
                left=compute_vals,
                color="#adb5bd",
                hatch="///",
                edgecolor="#495057",
                label="Download time (s, separated)",
            )

        ax_bar.set_yticks(y_pos)
        ax_bar.set_yticklabels(
            [f"{r.experiment_id}\n({r.cache_state})" for r in records], fontsize=8
        )
        ax_bar.invert_yaxis()
        ax_bar.set_xlabel("Wall-Clock Time (s)")
        ax_bar.set_title("Paired Cost & Quality Summary")
        ax_bar.grid(True, axis="x", linestyle=":", alpha=0.55)
        ax_bar.legend(loc="best", fontsize=8)

        max_total = max((c + d for c, d in zip(compute_vals, download_vals)), default=1.0)
        ax_bar.set_xlim(0.0, max(max_total * 1.92, 1.0))
        for idx, rec in enumerate(records):
            total = rec.compute_wall_sec + rec.download_time_sec
            rmse_txt = f"{rec.rmse_mmyr:.2f}" if np.isfinite(rec.rmse_mmyr) else "FAILED"
            ax_bar.text(
                total + max_total * 0.02,
                idx,
                f"RSS {rec.peak_rss_gb:.1f}GB | RMSE {rmse_txt} | Cov {rec.valid_pixel_retention_pct:.0f}%",
                va="center",
                fontsize=7.5,
                color="#1f2933",
            )

        cities = sorted({r.city_id for r in records})
        grades = sorted({r.validation_grade for r in records})
        sup = title or f"Dhara-Drishti Paired Cost-Quality Evaluation ({', '.join(cities)})"
        engine = fig.get_layout_engine()
        if engine is not None and hasattr(engine, "set"):
            engine.set(rect=(0.0, 0.06, 1.0, 0.94))
        fig.suptitle(sup, fontsize=12, fontweight="bold")
        fig.text(
            0.5,
            0.012,
            f"Validation Grade(s): {', '.join(grades)} | B0 is an internal reference, not ground truth | "
            "Edge border: black=cold, orange=warm_coreg",
            ha="center",
            fontsize=8,
            color="#495057",
        )
        fig.savefig(target_path, dpi=180, bbox_inches="tight", pad_inches=0.18)
        plt.close(fig)

    return target_path


def render_city_deformation_figure(
    product: Any,
    out_path: Path,
    *,
    city: Any = None,
    stage_metrics: Mapping[str, float] | Sequence[Any] | None = None,
    evaluation_grade: str = "C",
    title: str | None = None,
    ledger: Any = None,
) -> Path:
    """Render side-by-side masked LOS velocity map, formal uncertainty map, and optional stage cost bar."""
    vel = np.asarray(extract_field(product, "velocity_los_mmyr"), dtype=np.float32)
    vel_std = np.asarray(extract_field(product, "velocity_std_mmyr"), dtype=np.float32)
    mask = np.asarray(extract_field(product, "quality_mask"), dtype=bool)
    if vel.ndim != 2 or vel_std.shape != vel.shape or mask.shape != vel.shape:
        raise MappingError(
            f"Shape mismatch for deformation figure: vel={vel.shape}, std={vel_std.shape}, mask={mask.shape}."
        )

    valid_mask = mask & np.isfinite(vel)
    if int(np.count_nonzero(valid_mask)) == 0:
        raise MappingError("Cannot render city deformation figure with 0 valid pixels.")

    geometry = str(extract_field(product, "geometry", "LOS") or "LOS").upper()
    units = str(extract_field(product, "units", "mm/yr") or "mm/yr")
    city_id = str(
        extract_field(product, "city_id", None)
        or extract_field(city, "city_id", None)
        or "unknown_city"
    )
    experiment_id = str(extract_field(product, "experiment_id", "B0") or "B0")
    config_hash = str(extract_field(product, "config_hash", "") or "")
    epoch_dates = tuple(extract_field(product, "epoch_dates", ()) or ())
    epoch_span = (
        f"{format_iso_date(epoch_dates[0])} to {format_iso_date(epoch_dates[-1])}"
        if epoch_dates
        else "epochs N/A"
    )
    ref_rc = extract_field(product, "reference_rc", None)
    grade, disclaimer = get_validation_disclaimer(evaluation_grade)

    vel_masked = np.where(valid_mask, vel, np.nan)
    std_masked = np.where(valid_mask & np.isfinite(vel_std), vel_std, np.nan)

    stage_pairs: list[tuple[str, float]] = []
    if isinstance(stage_metrics, Mapping):
        stage_pairs = [(str(k), float(v)) for k, v in stage_metrics.items()]
    elif stage_metrics is not None:
        for item in stage_metrics:
            name = str(extract_field(item, "stage_name", extract_field(item, "stage", "stage")))
            wall = float(
                extract_field(item, "wall_sec", extract_field(item, "compute_wall_sec", 0.0))
            )
            stage_pairs.append((name, wall))

    n_panels = 3 if stage_pairs else 2
    target_path = Path(out_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    with mapping_stage_profiler("mapping_city_figure", target_path.parent, ledger):
        plt, TwoSlopeNorm = _load_plt()
        fig, axes = plt.subplots(
            1, n_panels, figsize=(5.4 * n_panels, 4.9), constrained_layout=True
        )
        if n_panels == 2:
            ax_vel, ax_std = axes
            ax_stage = None
        else:
            ax_vel, ax_std, ax_stage = axes

        cmap_vel = plt.get_cmap("RdBu").with_extremes(bad="#e5e7eb")
        vmax = float(np.nanpercentile(np.abs(vel_masked[valid_mask]), 98))
        vmax = max(vmax, 1.0)
        norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)

        im_vel = ax_vel.imshow(vel_masked, cmap=cmap_vel, norm=norm, interpolation="nearest")
        if ref_rc is not None and len(ref_rc) == 2:
            ax_vel.scatter(
                [int(ref_rc[1])],
                [int(ref_rc[0])],
                marker="^",
                c="#111111",
                s=75,
                label="Ref. pixel",
                zorder=5,
            )
            ax_vel.legend(loc="lower right", fontsize=8)
        cbar_vel = fig.colorbar(im_vel, ax=ax_vel, fraction=0.046, pad=0.04)
        cbar_vel.set_label(f"{geometry} Velocity ({units}; neg. = away/subsidence)")
        cov_pct = 100.0 * float(np.count_nonzero(valid_mask)) / float(valid_mask.size)
        ax_vel.set_title(f"{city_id} {geometry} Velocity ({experiment_id}, {cov_pct:.1f}% valid)")
        ax_vel.set_xlabel("Pixel Column (X)")
        ax_vel.set_ylabel("Pixel Row (Y)")

        cmap_std = plt.get_cmap("magma_r").with_extremes(bad="#e5e7eb")
        finite_std = std_masked[np.isfinite(std_masked)]
        std_max = float(np.nanpercentile(finite_std, 98)) if finite_std.size else 1.0
        im_std = ax_std.imshow(
            std_masked, cmap=cmap_std, vmin=0.0, vmax=max(std_max, 0.1), interpolation="nearest"
        )
        cbar_std = fig.colorbar(im_std, ax=ax_std, fraction=0.046, pad=0.04)
        cbar_std.set_label(f"Formal Std Error ({units})")
        ax_std.set_title(f"{geometry} Velocity Uncertainty (Grade {grade})")
        ax_std.set_xlabel("Pixel Column (X)")
        ax_std.set_ylabel("Pixel Row (Y)")

        if ax_stage is not None:
            names = [s[0] for s in stage_pairs]
            vals = [s[1] for s in stage_pairs]
            y_pos = np.arange(len(names))
            ax_stage.barh(y_pos, vals, color="#457b9d", alpha=0.9)
            ax_stage.set_yticks(y_pos)
            ax_stage.set_yticklabels(names, fontsize=8)
            ax_stage.invert_yaxis()
            ax_stage.set_xlabel("Wall-Clock Time (s)")
            ax_stage.set_title("Stage Compute Profile")
            ax_stage.grid(True, axis="x", linestyle=":", alpha=0.5)

        engine = fig.get_layout_engine()
        if engine is not None and hasattr(engine, "set"):
            engine.set(rect=(0.0, 0.06, 1.0, 0.94))
        fig.suptitle(
            title
            or f"Dhara-Drishti {city_id} ({experiment_id}) | {epoch_span} | hash {config_hash[:8]}",
            fontsize=11.5,
            fontweight="bold",
        )
        fig.text(0.5, 0.012, disclaimer, ha="center", fontsize=7.5, color="#374151")
        fig.savefig(target_path, dpi=180, bbox_inches="tight", pad_inches=0.18)
        plt.close(fig)

    return target_path


def render_multi_city_comparison_grid(
    city_bundles: Sequence[Mapping[str, Any]],
    out_path: Path,
    *,
    title: str | None = None,
    ledger: Any = None,
) -> Path:
    """Render per-city deformation panels side-by-side without cross-city averaging."""
    if not city_bundles:
        raise MappingError("Cannot render multi-city comparison grid from empty city_bundles.")

    target_path = Path(out_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    n_cities = len(city_bundles)

    with mapping_stage_profiler("mapping_multi_city_grid", target_path.parent, ledger):
        plt, TwoSlopeNorm = _load_plt()
        fig, axes = plt.subplots(
            1, n_cities, figsize=(5.2 * n_cities, 4.7), constrained_layout=True
        )
        if n_cities == 1:
            axes = [axes]

        cmap = plt.get_cmap("RdBu").with_extremes(bad="#e5e7eb")

        for ax, entry in zip(axes, city_bundles):
            product = entry.get("product")
            if product is None:
                raise MappingError("Each entry in city_bundles must include 'product'.")
            vel = np.asarray(extract_field(product, "velocity_los_mmyr"), dtype=np.float32)
            mask = np.asarray(extract_field(product, "quality_mask"), dtype=bool)
            valid = mask & np.isfinite(vel)
            if int(np.count_nonzero(valid)) == 0:
                raise MappingError("City entry has 0 valid velocity pixels.")

            city_id = str(extract_field(product, "city_id", entry.get("city_id", "city")))
            exp_id = str(extract_field(product, "experiment_id", "B0"))
            geometry = str(extract_field(product, "geometry", "LOS")).upper()
            grade = str(entry.get("validation_grade", "C")).upper()
            rmse = entry.get("rmse_mmyr")
            speedup = entry.get("compute_ratio_vs_b0")

            vmax = max(float(np.nanpercentile(np.abs(vel[valid]), 98)), 1.0)
            im = ax.imshow(
                np.where(valid, vel, np.nan),
                cmap=cmap,
                norm=TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax),
                interpolation="nearest",
            )
            cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
            cbar.set_label(f"{geometry} (mm/yr)")

            cov_pct = 100.0 * float(np.count_nonzero(valid)) / float(valid.size)
            subtitle_parts = [f"{city_id} [{exp_id}]", f"Grade {grade} | Cov {cov_pct:.1f}%"]
            if rmse is not None:
                subtitle_parts.append(f"RMSE_B0 {float(rmse):.2f} mm/yr")
            if speedup is not None:
                subtitle_parts.append(f"Cost {float(speedup):.2f}x B0")
            ax.set_title("\n".join(subtitle_parts), fontsize=9.5)
            ax.set_xlabel("X px")
            ax.set_ylabel("Y px")

        fig.suptitle(
            title or "Cross-City Deformation Transfer Comparison (Reported Separately Per City)",
            fontsize=11.5,
            fontweight="bold",
        )
        fig.savefig(target_path, dpi=180, bbox_inches="tight")
        plt.close(fig)

    return target_path
