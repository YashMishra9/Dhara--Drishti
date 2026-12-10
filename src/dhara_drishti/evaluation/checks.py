"""MOD-08 independent physical checks, GNSS/CGWB/B1 validators, and Evidence Grading.

Implements EVALUATION_PROTOCOL.md Sections 3, 5.2, 7, and 9:
- Stable-area residual noise floor (sigma_stable) and PH-06 baseline signal SNR stats.
- B1 published hotspot zone sanity verification (location, sign, magnitude scale).
- Grade A UNR NGL `.tenv3` GNSS parser and exact right-looking Sentinel-1 ENU-to-LOS projection.
- Grade B dual-geometry (asc/desc) cross-check and CGWB groundwater correlation.
- Mandatory Validation Evidence Grade (`A` / `B` / `C`) stamping and caveats.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal, Sequence

import numpy as np
import yaml
from scipy.stats import spearmanr

from dhara_drishti.evaluation.align import (
    HAS_PYPROJ,
    AlignedPairGrids,
    EvaluationContractError,
    RasterGrid,
    Transformer,
    align_baseline_and_candidate,
    validate_utm_epsg,
)

GRADE_A_CAVEAT = (
    "Grade A (Direct Geodetic): Validated against time-overlapping LOS-projected GNSS/levelling; "
    "note point-to-pixel footprint mismatch between monument antenna and InSAR resolution cell."
)
GRADE_B_CAVEAT = (
    "Grade B (Multi-Proxy Cross-Check): No direct GNSS truth available; report reflects "
    "cross-geometry (asc/desc), external processor (B2), or hydrological (CGWB) consistency "
    "alongside Delta_B0."
)
GRADE_C_CAVEAT = (
    "No independent geodetic truth available; quality metrics reflect consistency with "
    "conventional baseline B0 and published InSAR studies, not absolute accuracy."
)


@dataclass(frozen=True)
class StableAreaReport:
    """Empirical residual scatter over presumed-stable non-subsiding pixels."""

    stable_pixel_count: int
    stable_area_std_mmyr: float
    stable_area_mean_mmyr: float
    stable_area_median_mmyr: float
    stable_area_mad_mmyr: float


@dataclass(frozen=True)
class BaselineSignalStats:
    """PH-06 baseline calibration diagnostics (EVALUATION_PROTOCOL.md Section 9 Steps 1-2)."""

    stable_area_std_mmyr: float
    median_fit_std_mmyr: float | None
    p5_mmyr: float
    p95_mmyr: float
    peak_subsidence_mmyr: float
    signal_contrast_p5_p95_mmyr: float
    snr_vs_stable_noise: float


@dataclass(frozen=True)
class PublishedHotspotZone:
    """B1 published InSAR hotspot reference region and expected rate range."""

    name: str
    expected_sign: Literal["negative", "positive"]
    min_abs_rate_mmyr: float
    max_abs_rate_mmyr: float
    citation: str
    utm_bbox: tuple[float, float, float, float] | None = None
    mask: np.ndarray | None = None


@dataclass(frozen=True)
class B1ZoneCheckDetail:
    """Evaluation outcome for one published B1 hotspot zone."""

    name: str
    citation: str
    n_valid_pixels: int
    observed_p5_mmyr: float | None
    observed_p95_mmyr: float | None
    observed_peak_mmyr: float | None
    sign_match: bool
    magnitude_match: bool
    status: Literal["PASS", "WARN", "FAIL"]
    note: str


@dataclass(frozen=True)
class B1SanityReport:
    """Aggregate B1 published literature sanity check outcome."""

    status: Literal["PASS", "WARN", "FAIL", "NOT_CONFIGURED"]
    zone_details: tuple[B1ZoneCheckDetail, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class GnssVelocityEstimate:
    """Linear ENU velocity estimate (`mm/yr`) from a UNR `.tenv3` station time series."""

    station_id: str
    n_epochs: int
    start_date: date
    end_date: date
    ve_mmyr: float
    vn_mmyr: float
    vu_mmyr: float
    sig_ve_mmyr: float
    sig_vn_mmyr: float
    sig_vu_mmyr: float


@dataclass(frozen=True)
class GnssComparisonResult:
    """Comparison between InSAR LOS velocity and LOS-projected UNR GNSS velocities."""

    n_stations: int
    gnss_rmse_mmyr: float | None
    gnss_mae_mmyr: float | None
    station_deltas_mmyr: dict[str, float] = field(default_factory=dict)
    caveat: str = GRADE_A_CAVEAT


@dataclass(frozen=True)
class AscDescCheckResult:
    """Ascending vs descending cross-geometry consistency check."""

    n_common_pixels: int
    asc_desc_consistency_r: float | None
    mean_diff_mmyr: float | None
    rmse_diff_mmyr: float | None
    status: str


@dataclass(frozen=True)
class CgwbCheckResult:
    """CGWB groundwater depth trend correlation check (context only, not truth)."""

    n_wells: int
    pearson_r: float | None
    spearman_rho: float | None
    cgwb_correlation_note: str


@dataclass(frozen=True)
class ReferenceScreenResult:
    """Pre-PH-07 screening diagnostics for locked stable reference coordinates."""

    ref_latlon: tuple[float, float]
    ref_utm_xy: tuple[float, float]
    ref_row_col: tuple[int, int] | None
    in_bounds: bool
    is_interior: bool
    is_valid_finite: bool
    velocity_mmyr: float | None
    temporal_coherence: float | None
    backup_latlon: tuple[float, float] | None
    backup_velocity_mmyr: float | None
    backup_diff_mmyr: float | None
    sigma_stable_mmyr: float | None
    status: Literal["PASS", "WARN", "FAIL"]
    notes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class IndependentChecksReport:
    """Consolidated independent verification checks and validation evidence grade."""

    stable_area: StableAreaReport
    b1_report: B1SanityReport
    gnss_result: GnssComparisonResult | None
    asc_desc_result: AscDescCheckResult | None
    cgwb_result: CgwbCheckResult | None
    validation_grade: Literal["A", "B", "C"]
    grade_caveat: str


def compute_stable_area_noise(
    velocity_map: np.ndarray,
    valid_mask: np.ndarray,
    stable_mask: np.ndarray | None = None,
) -> StableAreaReport:
    """Measure residual velocity standard deviation (sigma_stable) over presumed-stable pixels."""
    vel = np.asarray(velocity_map, dtype=np.float64)
    mask = np.asarray(valid_mask, dtype=bool) & np.isfinite(vel)
    if stable_mask is not None:
        smask = np.asarray(stable_mask, dtype=bool)
        if smask.shape != vel.shape:
            raise EvaluationContractError(
                f"stable_mask shape {smask.shape} does not match velocity shape {vel.shape}."
            )
        mask = mask & smask

    n_px = int(np.count_nonzero(mask))
    if n_px < 2:
        raise EvaluationContractError(
            f"At least 2 valid finite pixels required for stable-area noise floor; got {n_px}."
        )

    vals = vel[mask]
    med = float(np.median(vals))
    mad = float(np.median(np.abs(vals - med)))
    return StableAreaReport(
        stable_pixel_count=n_px,
        stable_area_std_mmyr=float(np.std(vals, ddof=1)),
        stable_area_mean_mmyr=float(np.mean(vals)),
        stable_area_median_mmyr=med,
        stable_area_mad_mmyr=mad,
    )


def compute_baseline_signal_stats(
    baseline_grid: RasterGrid,
    stable_mask: np.ndarray,
) -> BaselineSignalStats:
    """Compute PH-06 baseline noise floor, fit precision, and signal SNR."""
    stable_rep = compute_stable_area_noise(
        baseline_grid.values, baseline_grid.effective_mask, stable_mask
    )
    valid_vals = baseline_grid.values[baseline_grid.effective_mask]
    if valid_vals.size == 0:
        raise EvaluationContractError("Baseline grid has 0 valid pixels.")

    p5 = float(np.percentile(valid_vals, 5.0))
    p95 = float(np.percentile(valid_vals, 95.0))
    peak_sub = float(np.min(valid_vals))
    contrast = p95 - p5

    med_fit_std: float | None = None
    if baseline_grid.std_err is not None:
        std_vals = baseline_grid.std_err[baseline_grid.effective_mask]
        finite_std = std_vals[np.isfinite(std_vals)]
        if finite_std.size > 0:
            med_fit_std = float(np.median(finite_std))

    snr = (
        abs(p5) / stable_rep.stable_area_std_mmyr
        if stable_rep.stable_area_std_mmyr > 1e-12
        else float("inf")
    )
    return BaselineSignalStats(
        stable_area_std_mmyr=stable_rep.stable_area_std_mmyr,
        median_fit_std_mmyr=med_fit_std,
        p5_mmyr=p5,
        p95_mmyr=p95,
        peak_subsidence_mmyr=peak_sub,
        signal_contrast_p5_p95_mmyr=contrast,
        snr_vs_stable_noise=snr,
    )


def _bbox_mask_on_grid(
    shape: tuple[int, int],
    transform: tuple[float, float, float, float, float, float],
    utm_bbox: tuple[float, float, float, float],
) -> np.ndarray:
    xmin, ymin, xmax, ymax = utm_bbox
    rows, cols = shape
    a, _, c, _, e, f = transform
    xs = c + (np.arange(cols, dtype=np.float64) + 0.5) * a
    ys = f + (np.arange(rows, dtype=np.float64) + 0.5) * e
    in_x = (xs >= xmin) & (xs <= xmax)
    in_y = (ys >= ymin) & (ys <= ymax)
    return np.outer(in_y, in_x)


def check_b1_hotspots(
    grid: RasterGrid,
    zones: Sequence[PublishedHotspotZone],
) -> B1SanityReport:
    """Verify whether observed velocities recover documented B1 hotspot sign and rate scale."""
    if not zones:
        return B1SanityReport(status="NOT_CONFIGURED", zone_details=())

    details: list[B1ZoneCheckDetail] = []
    any_fail = False
    any_warn = False

    for zone in zones:
        if zone.mask is not None:
            zmask = np.asarray(zone.mask, dtype=bool)
            if zmask.shape != grid.shape:
                raise EvaluationContractError(
                    f"B1 zone '{zone.name}' mask shape {zmask.shape} != grid shape {grid.shape}."
                )
        elif zone.utm_bbox is not None:
            zmask = _bbox_mask_on_grid(grid.shape, grid.transform, zone.utm_bbox)
        else:
            raise EvaluationContractError(
                f"B1 zone '{zone.name}' must provide either `mask` or `utm_bbox`."
            )

        eff = zmask & grid.effective_mask
        n_valid = int(np.count_nonzero(eff))
        if n_valid == 0:
            any_fail = True
            details.append(
                B1ZoneCheckDetail(
                    name=zone.name,
                    citation=zone.citation,
                    n_valid_pixels=0,
                    observed_p5_mmyr=None,
                    observed_p95_mmyr=None,
                    observed_peak_mmyr=None,
                    sign_match=False,
                    magnitude_match=False,
                    status="FAIL",
                    note="Zero valid pixels inside published hotspot zone.",
                )
            )
            continue

        vals = grid.values[eff]
        p5 = float(np.percentile(vals, 5.0))
        p95 = float(np.percentile(vals, 95.0))
        if zone.expected_sign == "negative":
            peak = float(np.min(vals))
            sign_ok = p5 < 0.0 and peak < 0.0
            mag = abs(peak)
        else:
            peak = float(np.max(vals))
            sign_ok = p95 > 0.0 and peak > 0.0
            mag = abs(peak)

        strict_mag_ok = zone.min_abs_rate_mmyr <= mag <= zone.max_abs_rate_mmyr
        order_mag_ok = (0.5 * zone.min_abs_rate_mmyr) <= mag <= (1.5 * zone.max_abs_rate_mmyr)

        if not sign_ok:
            status: Literal["PASS", "WARN", "FAIL"] = "FAIL"
            any_fail = True
            note = f"Expected {zone.expected_sign} deformation, observed peak={peak:.2f} mm/yr."
        elif strict_mag_ok:
            status = "PASS"
            note = f"Matches sign and rate range [{zone.min_abs_rate_mmyr}, {zone.max_abs_rate_mmyr}] mm/yr."
        elif order_mag_ok:
            status = "WARN"
            any_warn = True
            note = (
                f"Matches sign and order of magnitude (peak={peak:.2f} mm/yr vs "
                f"[{zone.min_abs_rate_mmyr}, {zone.max_abs_rate_mmyr}] mm/yr)."
            )
        else:
            status = "FAIL"
            any_fail = True
            note = (
                f"Magnitude mismatch: |peak|={mag:.2f} mm/yr outside order-of-magnitude "
                f"bounds [{0.5 * zone.min_abs_rate_mmyr}, {1.5 * zone.max_abs_rate_mmyr}] mm/yr."
            )

        details.append(
            B1ZoneCheckDetail(
                name=zone.name,
                citation=zone.citation,
                n_valid_pixels=n_valid,
                observed_p5_mmyr=p5,
                observed_p95_mmyr=p95,
                observed_peak_mmyr=peak,
                sign_match=sign_ok,
                magnitude_match=order_mag_ok,
                status=status,
                note=note,
            )
        )

    overall: Literal["PASS", "WARN", "FAIL"] = (
        "FAIL" if any_fail else ("WARN" if any_warn else "PASS")
    )
    return B1SanityReport(status=overall, zone_details=tuple(details))


def _decimal_year_to_date(dec_year: float) -> date:
    year = int(math.floor(dec_year))
    frac = dec_year - year
    days_in_year = 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365
    ordinal = max(0, min(days_in_year - 1, int(round(frac * days_in_year))))
    return date.fromordinal(date(year, 1, 1).toordinal() + ordinal)


def _fit_wls_slope(
    t_years: np.ndarray, y_mm: np.ndarray, sig_mm: np.ndarray
) -> tuple[float, float]:
    n = t_years.size
    if n < 3:
        raise EvaluationContractError(
            f"At least 3 GNSS epochs required to fit rate and std err; got {n}."
        )
    weights = np.where(np.isfinite(sig_mm) & (sig_mm > 0.0), 1.0 / (sig_mm**2), 1.0)
    w_sum = float(np.sum(weights))
    t_bar = float(np.sum(weights * t_years) / w_sum)
    y_bar = float(np.sum(weights * y_mm) / w_sum)
    dt = t_years - t_bar
    sxx = float(np.sum(weights * dt * dt))
    if sxx <= 0.0:
        raise EvaluationContractError("GNSS epochs span zero temporal duration.")
    slope = float(np.sum(weights * dt * (y_mm - y_bar)) / sxx)
    resid = (y_mm - y_bar) - slope * dt
    chi2_red = float(np.sum(weights * resid * resid) / max(1, n - 2))
    se_slope = math.sqrt(max(0.0, chi2_red / sxx))
    return slope, se_slope


def parse_unr_tenv3(
    source: Path | str,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> GnssVelocityEstimate:
    """Parse UNR NGL `.tenv3` text or file and estimate linear ENU velocities (`mm/yr`)."""
    if isinstance(source, Path) or (
        isinstance(source, str) and "\n" not in source and Path(source).exists()
    ):
        text = Path(source).read_text(encoding="utf-8")
    else:
        text = str(source)

    station_id = ""
    t_list: list[float] = []
    dates_list: list[date] = []
    east_mm: list[float] = []
    north_mm: list[float] = []
    up_mm: list[float] = []
    sig_e_mm: list[float] = []
    sig_n_mm: list[float] = []
    sig_u_mm: list[float] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.lower().startswith("site "):
            continue
        parts = line.split()
        if len(parts) < 17:
            continue
        site = parts[0]
        try:
            dec_yr = float(parts[2])
            e_m = float(parts[8])
            n_m = float(parts[10])
            u_m = float(parts[12])
            se_m = float(parts[14])
            sn_m = float(parts[15])
            su_m = float(parts[16])
        except ValueError:
            continue

        epoch_dt = _decimal_year_to_date(dec_yr)
        if start_date is not None and epoch_dt < start_date:
            continue
        if end_date is not None and epoch_dt > end_date:
            continue

        if not station_id:
            station_id = site
        t_list.append(dec_yr)
        dates_list.append(epoch_dt)
        east_mm.append(e_m * 1000.0)
        north_mm.append(n_m * 1000.0)
        up_mm.append(u_m * 1000.0)
        sig_e_mm.append(se_m * 1000.0)
        sig_n_mm.append(sn_m * 1000.0)
        sig_u_mm.append(su_m * 1000.0)

    if len(t_list) < 3:
        raise EvaluationContractError(
            f"UNR .tenv3 input yielded only {len(t_list)} overlapping epochs (need >= 3)."
        )

    t_arr = np.asarray(t_list, dtype=np.float64)
    ve, se_ve = _fit_wls_slope(t_arr, np.asarray(east_mm), np.asarray(sig_e_mm))
    vn, se_vn = _fit_wls_slope(t_arr, np.asarray(north_mm), np.asarray(sig_n_mm))
    vu, se_vu = _fit_wls_slope(t_arr, np.asarray(up_mm), np.asarray(sig_u_mm))

    return GnssVelocityEstimate(
        station_id=station_id,
        n_epochs=len(t_list),
        start_date=min(dates_list),
        end_date=max(dates_list),
        ve_mmyr=ve,
        vn_mmyr=vn,
        vu_mmyr=vu,
        sig_ve_mmyr=se_ve,
        sig_vn_mmyr=se_vn,
        sig_vu_mmyr=se_vu,
    )


def project_enu_to_los(
    ve_mmyr: float,
    vn_mmyr: float,
    vu_mmyr: float,
    incidence_deg: float,
    heading_deg: float,
) -> float:
    """Project 3D East-North-Up velocity (`mm/yr`) to right-looking SAR LOS (`mm/yr`).

    Follows the MintPy/ISCE2 convention where positive LOS velocity represents motion
    toward the satellite (so vertical uplift `vu > 0` yields `v_los > 0`, subsidence `vu < 0`
    yields `v_los < 0`):
        u_e = -sin(inc) * cos(heading)
        u_n =  sin(inc) * sin(heading)
        u_u =  cos(inc)
    """
    inc_rad = math.radians(incidence_deg)
    hdg_rad = math.radians(heading_deg)
    u_e = -math.sin(inc_rad) * math.cos(hdg_rad)
    u_n = math.sin(inc_rad) * math.sin(hdg_rad)
    u_u = math.cos(inc_rad)
    return float(ve_mmyr * u_e + vn_mmyr * u_n + vu_mmyr * u_u)


def check_gnss_agreement(
    grid: RasterGrid,
    gnss_stations: Sequence[GnssVelocityEstimate],
    station_utm_xy: dict[str, tuple[float, float]],
    *,
    incidence_deg: float,
    heading_deg: float,
    buffer_radius_m: float = 200.0,
) -> GnssComparisonResult:
    """Compare InSAR LOS velocities around GNSS coordinates against LOS-projected GNSS."""
    if not gnss_stations:
        return GnssComparisonResult(n_stations=0, gnss_rmse_mmyr=None, gnss_mae_mmyr=None)

    rows, cols = grid.shape
    a, _, c, _, e, f = grid.transform
    xs = c + (np.arange(cols, dtype=np.float64) + 0.5) * a
    ys = f + (np.arange(rows, dtype=np.float64) + 0.5) * e
    x_grid, y_grid = np.meshgrid(xs, ys)

    deltas: dict[str, float] = {}
    sq_errs: list[float] = []
    abs_errs: list[float] = []

    for st in gnss_stations:
        if st.station_id not in station_utm_xy:
            continue
        sx, sy = station_utm_xy[st.station_id]
        dist2 = (x_grid - sx) ** 2 + (y_grid - sy) ** 2
        within = (dist2 <= buffer_radius_m**2) & grid.effective_mask
        if not np.any(within):
            continue
        insar_los = float(np.mean(grid.values[within]))
        gnss_los = project_enu_to_los(
            st.ve_mmyr, st.vn_mmyr, st.vu_mmyr, incidence_deg=incidence_deg, heading_deg=heading_deg
        )
        diff = insar_los - gnss_los
        deltas[st.station_id] = diff
        sq_errs.append(diff * diff)
        abs_errs.append(abs(diff))

    if not sq_errs:
        return GnssComparisonResult(n_stations=0, gnss_rmse_mmyr=None, gnss_mae_mmyr=None)

    return GnssComparisonResult(
        n_stations=len(sq_errs),
        gnss_rmse_mmyr=math.sqrt(sum(sq_errs) / len(sq_errs)),
        gnss_mae_mmyr=sum(abs_errs) / len(abs_errs),
        station_deltas_mmyr=deltas,
    )


def check_asc_desc_consistency(
    asc_grid: RasterGrid,
    desc_grid: RasterGrid,
) -> AscDescCheckResult:
    """Evaluate spatial pattern consistency between aligned ascending and descending LOS grids."""
    aligned: AlignedPairGrids = align_baseline_and_candidate(asc_grid, desc_grid)
    mask = aligned.common_mask
    n_px = int(np.count_nonzero(mask))
    if n_px < 3:
        return AscDescCheckResult(
            n_common_pixels=n_px,
            asc_desc_consistency_r=None,
            mean_diff_mmyr=None,
            rmse_diff_mmyr=None,
            status="INSUFFICIENT_OVERLAP",
        )

    v_asc = aligned.b0_bulk[mask]
    v_desc = aligned.exp_bulk[mask]
    diff = v_desc - v_asc
    mean_diff = float(np.mean(diff))
    rmse_diff = float(np.sqrt(np.mean(diff * diff)))

    if float(np.std(v_asc)) <= 1e-12 or float(np.std(v_desc)) <= 1e-12:
        r_val: float | None = None
        status = "ZERO_VARIANCE"
    else:
        a_c = v_asc - np.mean(v_asc)
        d_c = v_desc - np.mean(v_desc)
        r_val = float(np.sum(a_c * d_c) / math.sqrt(float(np.sum(a_c**2)) * float(np.sum(d_c**2))))
        r_val = max(-1.0, min(1.0, r_val))
        status = "OK"

    return AscDescCheckResult(
        n_common_pixels=n_px,
        asc_desc_consistency_r=r_val,
        mean_diff_mmyr=mean_diff,
        rmse_diff_mmyr=rmse_diff,
        status=status,
    )


def check_cgwb_correlation(
    grid: RasterGrid,
    well_utm_xy: dict[str, tuple[float, float]],
    well_head_trend_mbgl_yr: dict[str, float],
    *,
    buffer_radius_m: float = 500.0,
) -> CgwbCheckResult:
    """Correlate InSAR LOS rates at CGWB wells with groundwater depth trends (`mbgl/yr`).

    Note: Positive `mbgl/yr` indicates falling water table (greater depth below ground),
    typically associated with negative LOS velocity (subsidence). This check provides
    physical attribution context (`X2`), not standalone accuracy truth.
    """
    rows, cols = grid.shape
    a, _, c, _, e, f = grid.transform
    xs = c + (np.arange(cols, dtype=np.float64) + 0.5) * a
    ys = f + (np.arange(rows, dtype=np.float64) + 0.5) * e
    x_grid, y_grid = np.meshgrid(xs, ys)

    insar_vals: list[float] = []
    gw_vals: list[float] = []
    for wid, (wx, wy) in well_utm_xy.items():
        if wid not in well_head_trend_mbgl_yr:
            continue
        dist2 = (x_grid - wx) ** 2 + (y_grid - wy) ** 2
        within = (dist2 <= buffer_radius_m**2) & grid.effective_mask
        if not np.any(within):
            continue
        insar_vals.append(float(np.mean(grid.values[within])))
        gw_vals.append(float(well_head_trend_mbgl_yr[wid]))

    n_wells = len(insar_vals)
    if n_wells < 3:
        return CgwbCheckResult(
            n_wells=n_wells,
            pearson_r=None,
            spearman_rho=None,
            cgwb_correlation_note=f"Insufficient matched CGWB wells ({n_wells} < 3); N/A.",
        )

    x_arr = np.asarray(insar_vals, dtype=np.float64)
    y_arr = np.asarray(gw_vals, dtype=np.float64)
    if float(np.std(x_arr)) <= 1e-12 or float(np.std(y_arr)) <= 1e-12:
        return CgwbCheckResult(
            n_wells=n_wells,
            pearson_r=None,
            spearman_rho=None,
            cgwb_correlation_note=f"{n_wells} wells matched, zero variance across samples.",
        )

    xc = x_arr - np.mean(x_arr)
    yc = y_arr - np.mean(y_arr)
    pearson_r = float(np.sum(xc * yc) / math.sqrt(float(np.sum(xc**2)) * float(np.sum(yc**2))))
    rho = float(spearmanr(x_arr, y_arr).statistic)
    return CgwbCheckResult(
        n_wells=n_wells,
        pearson_r=pearson_r,
        spearman_rho=rho if math.isfinite(rho) else None,
        cgwb_correlation_note=(
            f"n={n_wells} CGWB wells within {buffer_radius_m:.0f}m: "
            f"Pearson r={pearson_r:.3f}, Spearman rho={rho:.3f}."
        ),
    )


def determine_validation_grade(
    gnss_result: GnssComparisonResult | None,
    asc_desc_result: AscDescCheckResult | None = None,
    cgwb_result: CgwbCheckResult | None = None,
    has_b2_check: bool = False,
) -> tuple[Literal["A", "B", "C"], str]:
    """Stamp explicit Validation Evidence Grade (`A` / `B` / `C`) and mandatory caveat."""
    if (
        gnss_result is not None
        and gnss_result.n_stations > 0
        and gnss_result.gnss_rmse_mmyr is not None
    ):
        return ("A", GRADE_A_CAVEAT)

    has_asc_desc = (
        asc_desc_result is not None and asc_desc_result.asc_desc_consistency_r is not None
    )
    has_cgwb = cgwb_result is not None and cgwb_result.n_wells >= 3
    if has_asc_desc or has_cgwb or has_b2_check:
        return ("B", GRADE_B_CAVEAT)

    return ("C", GRADE_C_CAVEAT)


def run_independent_checks(
    grid: RasterGrid,
    *,
    stable_mask: np.ndarray | None = None,
    b1_zones: Sequence[PublishedHotspotZone] = (),
    gnss_stations: Sequence[GnssVelocityEstimate] = (),
    station_utm_xy: dict[str, tuple[float, float]] | None = None,
    incidence_deg: float = 39.0,
    heading_deg: float = -13.0,
    asc_or_desc_partner: RasterGrid | None = None,
    well_utm_xy: dict[str, tuple[float, float]] | None = None,
    well_head_trend_mbgl_yr: dict[str, float] | None = None,
    has_b2_check: bool = False,
) -> IndependentChecksReport:
    """Execute all configured independent sanity & geodetic checks and assign Grade A/B/C."""
    stable_rep = compute_stable_area_noise(grid.values, grid.effective_mask, stable_mask)
    b1_rep = check_b1_hotspots(grid, b1_zones)

    gnss_res: GnssComparisonResult | None = None
    if gnss_stations and station_utm_xy:
        gnss_res = check_gnss_agreement(
            grid,
            gnss_stations,
            station_utm_xy,
            incidence_deg=incidence_deg,
            heading_deg=heading_deg,
        )

    asc_desc_res: AscDescCheckResult | None = None
    if asc_or_desc_partner is not None:
        asc_desc_res = check_asc_desc_consistency(grid, asc_or_desc_partner)

    cgwb_res: CgwbCheckResult | None = None
    if well_utm_xy and well_head_trend_mbgl_yr:
        cgwb_res = check_cgwb_correlation(grid, well_utm_xy, well_head_trend_mbgl_yr)

    grade, caveat = determine_validation_grade(
        gnss_res, asc_desc_res, cgwb_res, has_b2_check=has_b2_check
    )
    return IndependentChecksReport(
        stable_area=stable_rep,
        b1_report=b1_rep,
        gnss_result=gnss_res,
        asc_desc_result=asc_desc_res,
        cgwb_result=cgwb_res,
        validation_grade=grade,
        grade_caveat=caveat,
    )


def wgs84_to_utm_xy(lat_deg: float, lon_deg: float, utm_epsg: int) -> tuple[float, float]:
    """Project WGS84 `(lat_deg, lon_deg)` to metric WGS84 UTM `(easting, northing)`."""
    epsg = validate_utm_epsg(utm_epsg)
    if HAS_PYPROJ and Transformer is not None:
        transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
        easting, northing = transformer.transform(float(lon_deg), float(lat_deg))
        return (float(easting), float(northing))

    is_north = 32601 <= epsg <= 32660
    is_south = 32701 <= epsg <= 32760
    if not (is_north or is_south):
        raise EvaluationContractError(
            f"Pure-Python UTM fallback requires WGS84 UTM EPSG (326xx/327xx); got EPSG:{epsg}."
        )
    zone = epsg % 100
    lon0 = math.radians((zone - 1) * 6.0 - 180.0 + 3.0)
    phi = math.radians(float(lat_deg))
    lam = math.radians(float(lon_deg))

    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)
    k0 = 0.9996

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    tan_phi = math.tan(phi)
    n_val = a / math.sqrt(1.0 - e2 * sin_phi * sin_phi)
    t_val = tan_phi * tan_phi
    c_val = ep2 * cos_phi * cos_phi
    a_val = cos_phi * (lam - lon0)

    e4 = e2 * e2
    e6 = e4 * e2
    m_val = a * (
        (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * phi
        - (3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * math.sin(2.0 * phi)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * math.sin(4.0 * phi)
        - (35.0 * e6 / 3072.0) * math.sin(6.0 * phi)
    )
    easting = 500000.0 + k0 * n_val * (
        a_val
        + (1.0 - t_val + c_val) * (a_val**3) / 6.0
        + (5.0 - 18.0 * t_val + t_val * t_val + 72.0 * c_val - 58.0 * ep2) * (a_val**5) / 120.0
    )
    northing = (0.0 if is_north else 10000000.0) + k0 * (
        m_val
        + n_val
        * tan_phi
        * (
            0.5 * a_val * a_val
            + (5.0 - t_val + 9.0 * c_val + 4.0 * c_val * c_val) * (a_val**4) / 24.0
            + (61.0 - 58.0 * t_val + t_val * t_val + 600.0 * c_val - 330.0 * ep2)
            * (a_val**6)
            / 720.0
        )
    )
    return (float(easting), float(northing))


def wgs84_bbox_to_utm(
    bounds_wsen: tuple[float, float, float, float],
    utm_epsg: int,
) -> tuple[float, float, float, float]:
    """Project WGS84 `[west, south, east, north]` to UTM `[xmin, ymin, xmax, ymax]`."""
    west, south, east, north = (float(v) for v in bounds_wsen)
    corners = [
        wgs84_to_utm_xy(south, west, utm_epsg),
        wgs84_to_utm_xy(south, east, utm_epsg),
        wgs84_to_utm_xy(north, west, utm_epsg),
        wgs84_to_utm_xy(north, east, utm_epsg),
    ]
    xs = [pt[0] for pt in corners]
    ys = [pt[1] for pt in corners]
    return (min(xs), min(ys), max(xs), max(ys))


def load_b1_hotspot_zones(
    config_path: Path | str,
    city_id: str,
    *,
    utm_epsg: int | None = None,
    primary_only: bool = True,
) -> tuple[PublishedHotspotZone, ...]:
    """Load `PublishedHotspotZone` definitions for `city_id` from a B1 hotspot YAML."""
    cfg_path = Path(config_path)
    if not cfg_path.exists():
        raise EvaluationContractError(f"B1 hotspot config not found: {cfg_path}")
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("cities"), dict):
        raise EvaluationContractError(f"Invalid B1 hotspot YAML structure in {cfg_path}")
    city_block = raw["cities"].get(city_id)
    if not isinstance(city_block, dict):
        raise EvaluationContractError(f"City '{city_id}' missing from B1 hotspot config {cfg_path}")

    target_epsg = validate_utm_epsg(
        utm_epsg if utm_epsg is not None else city_block.get("utm_epsg")
    )
    zones: list[PublishedHotspotZone] = []
    for entry in city_block.get("zones", []):
        is_primary = bool(entry.get("primary_subsidence_check", True))
        if primary_only and not is_primary:
            continue
        wgs = entry.get("wgs84_bbox")
        utm_raw = entry.get("utm_bbox")
        if utm_raw is not None:
            utm_box = tuple(float(v) for v in utm_raw[:4])
            utm_bbox = (utm_box[0], utm_box[1], utm_box[2], utm_box[3])
        elif wgs is not None and len(wgs) == 4:
            utm_bbox = wgs84_bbox_to_utm(
                (float(wgs[0]), float(wgs[1]), float(wgs[2]), float(wgs[3])), target_epsg
            )
        else:
            raise EvaluationContractError(
                f"B1 zone '{entry.get('name', '?')}' lacks `wgs84_bbox` or `utm_bbox`."
            )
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


def screen_reference_point(
    grid: RasterGrid,
    ref_latlon: tuple[float, float],
    *,
    backup_latlon: tuple[float, float] | None = None,
    min_temporal_coherence: float = 0.70,
    min_edge_margin_px: int = 2,
    sigma_stable_mmyr: float | None = None,
) -> ReferenceScreenResult:
    """Screen locked reference point for finite coverage, interior margin, and coherence."""
    lat, lon = float(ref_latlon[0]), float(ref_latlon[1])
    rx, ry = wgs84_to_utm_xy(lat, lon, grid.crs_epsg)
    a, _, c, _, e, f = grid.transform
    rows, cols = grid.shape
    col = int(math.floor((rx - c) / a))
    row = int(math.floor((ry - f) / e))
    in_bounds = (0 <= row < rows) and (0 <= col < cols)

    notes: list[str] = []
    if not in_bounds:
        return ReferenceScreenResult(
            ref_latlon=(lat, lon),
            ref_utm_xy=(rx, ry),
            ref_row_col=None,
            in_bounds=False,
            is_interior=False,
            is_valid_finite=False,
            velocity_mmyr=None,
            temporal_coherence=None,
            backup_latlon=backup_latlon,
            backup_velocity_mmyr=None,
            backup_diff_mmyr=None,
            sigma_stable_mmyr=sigma_stable_mmyr,
            status="FAIL",
            notes=("Locked reference coordinate falls outside raster grid bounds.",),
        )

    is_interior = (
        min_edge_margin_px <= row < rows - min_edge_margin_px
        and min_edge_margin_px <= col < cols - min_edge_margin_px
    )
    is_valid = bool(grid.effective_mask[row, col])
    vel_val = float(grid.values[row, col]) if is_valid else None
    coh_val: float | None = None
    if grid.temporal_coherence is not None:
        raw_coh = float(grid.temporal_coherence[row, col])
        if math.isfinite(raw_coh):
            coh_val = raw_coh

    backup_vel: float | None = None
    backup_diff: float | None = None
    if backup_latlon is not None:
        bx, by = wgs84_to_utm_xy(float(backup_latlon[0]), float(backup_latlon[1]), grid.crs_epsg)
        bcol = int(math.floor((bx - c) / a))
        brow = int(math.floor((by - f) / e))
        if (0 <= brow < rows) and (0 <= bcol < cols) and bool(grid.effective_mask[brow, bcol]):
            backup_vel = float(grid.values[brow, bcol])
            if vel_val is not None:
                backup_diff = abs(vel_val - backup_vel)

    status: Literal["PASS", "WARN", "FAIL"] = "PASS"
    if not is_valid or vel_val is None:
        status = "FAIL"
        notes.append("Reference pixel is masked or non-finite.")
    if coh_val is not None and coh_val < min_temporal_coherence:
        status = "FAIL"
        notes.append(f"Reference temporal_coherence={coh_val:.3f} < {min_temporal_coherence:.2f}.")
    if not is_interior:
        if status == "PASS":
            status = "WARN"
        notes.append(
            f"Reference pixel ({row}, {col}) lies within {min_edge_margin_px}px of grid edge."
        )
    if (
        backup_diff is not None
        and sigma_stable_mmyr is not None
        and sigma_stable_mmyr > 0.0
        and backup_diff > sigma_stable_mmyr
    ):
        if status == "PASS":
            status = "WARN"
        notes.append(
            f"|v_ref - v_backup|={backup_diff:.2f} mm/yr exceeds 1.0*sigma_stable ({sigma_stable_mmyr:.2f})."
        )
    if not notes:
        notes.append(
            "Reference pixel passes interior, validity, coherence, and stability screening."
        )

    return ReferenceScreenResult(
        ref_latlon=(lat, lon),
        ref_utm_xy=(rx, ry),
        ref_row_col=(row, col),
        in_bounds=True,
        is_interior=is_interior,
        is_valid_finite=is_valid,
        velocity_mmyr=vel_val,
        temporal_coherence=coh_val,
        backup_latlon=backup_latlon,
        backup_velocity_mmyr=backup_vel,
        backup_diff_mmyr=backup_diff,
        sigma_stable_mmyr=sigma_stable_mmyr,
        status=status,
        notes=tuple(notes),
    )
