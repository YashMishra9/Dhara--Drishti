"""Benchmark SNAPHU vs. tophu CPU unwrapping cost and accuracy for PH-02 (WS-B).

Runs on Linux/WSL2 inside an environment containing `rasterio`, `snaphu`,
and `tophu`, profiling every backend with MOD-02 `profile_stage` and reporting
paired runtime, peak RSS, and unwrapped phase error metrics.
"""

from __future__ import annotations

import argparse
import json
import math
import tempfile
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np

from dhara_drishti.interferometry.unwrap import (
    unwrap_raster_with_snaphu,
    unwrap_raster_with_tophu,
)
from dhara_drishti.telemetry.manifest import hardware_snapshot, write_json
from dhara_drishti.telemetry.profiler import CostLedger, profile_stage


@dataclass(frozen=True)
class BenchmarkRow:
    """Single paired cost-quality measurement for one grid size and backend."""

    grid_size: str
    pixels: int
    backend: str
    status: str
    wall_sec: float | None
    cpu_sec: float | None
    peak_rss_mb: float | None
    valid_retention_pct: float | None
    rmse_rad: float | None
    p95_abs_err_rad: float | None
    peak_err_rad: float | None
    error: str | None = None


def _build_realistic_interferogram(
    rows: int,
    cols: int,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build wrapped noisy complex interferogram with multi-fringe subsidence lobes."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:rows, 0:cols]
    y_norm = yy / max(1, rows - 1)
    x_norm = xx / max(1, cols - 1)

    # Localized urban subsidence bowls (-14 rad peak, ~2.2 full fringes) + gentle orbital plane
    lobe1 = -14.0 * np.exp(-(((y_norm - 0.42) ** 2) / 0.018 + ((x_norm - 0.48) ** 2) / 0.022))
    lobe2 = -8.5 * np.exp(-(((y_norm - 0.68) ** 2) / 0.012 + ((x_norm - 0.72) ** 2) / 0.015))
    ramp = 1.6 * y_norm - 1.1 * x_norm
    true_phase = (lobe1 + lobe2 + ramp).astype(np.float32)

    # Realistic urban high-coherence background with low-coherence patches (vegetation/water-like)
    coh = np.full((rows, cols), 0.78, dtype=np.float32)
    low_coh_patch = (((y_norm - 0.22) ** 2) / 0.010 + ((x_norm - 0.75) ** 2) / 0.010) < 1.0
    coh[low_coh_patch] = 0.22
    coh += rng.normal(0.0, 0.05, size=(rows, cols)).astype(np.float32)
    coh = np.clip(coh, 0.08, 0.96).astype(np.float32)

    # Spatial phase noise inversely coupled to coherence
    noise_sigma = np.where(coh >= 0.4, 0.18 * (1.0 - coh), 0.95)
    noisy_phase = true_phase + rng.normal(0.0, noise_sigma).astype(np.float32)
    igram = (coh * np.exp(1j * noisy_phase)).astype(np.complex64)
    return igram, coh, true_phase


def _write_test_geotiffs(
    work_dir: Path,
    igram: np.ndarray,
    coh: np.ndarray,
) -> tuple[Path, Path]:
    import rasterio  # type: ignore
    from rasterio.transform import from_origin  # type: ignore

    rows, cols = igram.shape
    transform = from_origin(700000.0, 3170000.0, 20.0, 20.0)
    int_path = work_dir / f"filt_fine_{rows}x{cols}.int"
    cor_path = work_dir / f"coh_{rows}x{cols}.cor"

    with rasterio.open(
        int_path,
        "w",
        driver="GTiff",
        height=rows,
        width=cols,
        count=1,
        dtype="complex64",
        crs="EPSG:32643",
        transform=transform,
    ) as dst:
        dst.write(igram, 1)

    with rasterio.open(
        cor_path,
        "w",
        driver="GTiff",
        height=rows,
        width=cols,
        count=1,
        dtype="float32",
        crs="EPSG:32643",
        transform=transform,
    ) as dst:
        dst.write(coh, 1)

    return int_path, cor_path


def _evaluate_unwrapped(
    unw_path: Path,
    true_phase: np.ndarray,
    coh: np.ndarray,
    eval_coh_min: float = 0.35,
) -> tuple[float, float, float, float]:
    import rasterio  # type: ignore

    with rasterio.open(unw_path) as src:
        unw = src.read(1).astype(np.float64)

    eval_mask = (coh >= eval_coh_min) & np.isfinite(unw) & np.isfinite(true_phase)
    total_target = int(np.count_nonzero(coh >= eval_coh_min))
    valid_count = int(np.count_nonzero(eval_mask))
    retention = 100.0 * valid_count / max(1, total_target)
    if valid_count == 0:
        return retention, math.nan, math.nan, math.nan

    # Align constant phase ambiguity on high-coherence reference core
    ref_mask = eval_mask & (coh >= 0.70) & (np.abs(true_phase) < 2.0)
    if int(np.count_nonzero(ref_mask)) == 0:
        ref_mask = eval_mask
    offset = float(np.nanmedian(unw[ref_mask] - true_phase[ref_mask]))
    residual = unw[eval_mask] - offset - true_phase[eval_mask]

    rmse = float(np.sqrt(np.mean(residual**2)))
    p95 = float(np.percentile(np.abs(residual), 95))
    peak_idx = np.unravel_index(int(np.argmin(true_phase)), true_phase.shape)
    peak_err = (
        float(abs((unw[peak_idx] - offset) - true_phase[peak_idx]))
        if np.isfinite(unw[peak_idx])
        else math.nan
    )
    return retention, rmse, p95, peak_err


def run_benchmark(sizes: tuple[int, ...], report_json: Path | None = None) -> dict[str, Any]:
    rows_out: list[BenchmarkRow] = []
    with tempfile.TemporaryDirectory(prefix="dhara_ph02_unwrap_") as tmp_str:
        root = Path(tmp_str)
        hw = hardware_snapshot(root)

        for size in sizes:
            size_dir = root / f"grid_{size}"
            size_dir.mkdir(parents=True, exist_ok=True)
            igram, coh, true_phase = _build_realistic_interferogram(size, size)
            int_path, cor_path = _write_test_geotiffs(size_dir, igram, coh)
            ntiles = (2, 2) if size >= 512 else (1, 1)

            configs: list[tuple[str, Any]] = [
                (
                    "snaphu_py",
                    lambda u, c: unwrap_raster_with_snaphu(
                        int_path,
                        cor_path,
                        u,
                        c,
                        multilook_looks=(4, 2),
                        min_coherence=0.1,
                        ntiles=ntiles,
                    ),
                ),
                (
                    "tophu_snaphu",
                    lambda u, c: unwrap_raster_with_tophu(
                        int_path,
                        cor_path,
                        u,
                        c,
                        multilook_looks=(4, 2),
                        downsample_factor=(2, 2),
                        ntiles=ntiles,
                        callback="snaphu",
                        min_coherence=0.1,
                    ),
                ),
                (
                    "tophu_icu",
                    lambda u, c: unwrap_raster_with_tophu(
                        int_path,
                        cor_path,
                        u,
                        c,
                        multilook_looks=(4, 2),
                        downsample_factor=(2, 2),
                        ntiles=ntiles,
                        callback="icu",
                        min_coherence=0.1,
                    ),
                ),
            ]

            for backend, fn in configs:
                run_dir = size_dir / backend
                run_dir.mkdir(parents=True, exist_ok=True)
                cfg_hash = sha256(f"{size}:{backend}".encode()).hexdigest()
                ledger = CostLedger(
                    run_id=f"bench_{size}_{backend}",
                    config_hash=cfg_hash,
                    hardware_snapshot=hw,
                    event_path=run_dir / "stage_events.jsonl",
                    scratch_dirs=(run_dir,),
                )
                unw_path = run_dir / "unw.tif"
                cc_path = run_dir / "conncomp.tif"
                try:
                    with profile_stage(f"unwrap_{backend}", run_dir, ledger, module_id="MOD-05"):
                        fn(unw_path, cc_path)
                    rec = ledger.stages[-1]
                    retention, rmse, p95, peak_err = _evaluate_unwrapped(unw_path, true_phase, coh)
                    peak_rss_mb = (
                        (rec.peak_rss_bytes / (1024.0 * 1024.0))
                        if rec.peak_rss_bytes is not None
                        else None
                    )
                    rows_out.append(
                        BenchmarkRow(
                            grid_size=f"{size}x{size}",
                            pixels=size * size,
                            backend=backend,
                            status="COMPLETED",
                            wall_sec=round(rec.wall_sec, 4),
                            cpu_sec=round(rec.cpu_sec, 4) if rec.cpu_sec is not None else None,
                            peak_rss_mb=round(peak_rss_mb, 2) if peak_rss_mb is not None else None,
                            valid_retention_pct=round(retention, 2),
                            rmse_rad=round(rmse, 4),
                            p95_abs_err_rad=round(p95, 4),
                            peak_err_rad=round(peak_err, 4),
                        )
                    )
                except Exception as exc:
                    rows_out.append(
                        BenchmarkRow(
                            grid_size=f"{size}x{size}",
                            pixels=size * size,
                            backend=backend,
                            status="FAILED",
                            wall_sec=None,
                            cpu_sec=None,
                            peak_rss_mb=None,
                            valid_retention_pct=None,
                            rmse_rad=None,
                            p95_abs_err_rad=None,
                            peak_err_rad=None,
                            error=f"{type(exc).__name__}: {exc}",
                        )
                    )

        payload = {
            "hardware": hw,
            "sizes": list(sizes),
            "results": [asdict(row) for row in rows_out],
        }
        if report_json is not None:
            write_json(report_json, payload)
        return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", default="256,512,1024", help="Comma-separated square grid sizes")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args(argv)
    sizes = tuple(int(s.strip()) for s in args.sizes.split(",") if s.strip())
    payload = run_benchmark(sizes, report_json=args.json_out)
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
