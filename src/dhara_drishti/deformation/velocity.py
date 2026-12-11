"""LOS velocity estimation, formal slope uncertainty, and MOD-06 entrypoint.

Fits linear Line-of-Sight (LOS) deformation velocity (`mm/yr`) and formal fit
standard error (`mm/yr`) from epoch displacement time series, emits quality masks,
and optionally delegates to MintPy (`smallbaselineApp.py`) when configured.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np

from dhara_drishti.deformation.closure import PhaseClosureReport, evaluate_phase_closure
from dhara_drishti.deformation.inversion import (
    SENTINEL1_C_BAND_WAVELENGTH_M,
    InversionError,
    build_mintpy_config_text,
    invert_sbas_network,
)
from dhara_drishti.interferometry.unwrap import UnwrappedStackManifest, stage_profiler

LOGGER = logging.getLogger("dhara_drishti.deformation.velocity")

DAYS_PER_JULIAN_YEAR = 365.25


def _resolve_mintpy_cli(name: str) -> str | None:
    """Resolve MintPy/GDAL CLI binaries on PATH or inside the active interpreter's bin dir."""
    resolved = shutil.which(name)
    if resolved is not None:
        return resolved
    candidate = Path(sys.executable).resolve().parent / name
    return str(candidate) if candidate.is_file() else None


def _expose_mintpy_environment() -> None:
    """Ensure active env bin, PROJ, and GDAL directories are exposed in os.environ."""
    bin_dir = str(Path(sys.executable).resolve().parent)
    parts = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    if bin_dir not in parts:
        os.environ["PATH"] = os.pathsep.join([bin_dir, *parts])
    prefix = Path(sys.prefix)
    proj_dir = prefix / "share" / "proj"
    gdal_dir = prefix / "share" / "gdal"
    gdal_plugins = prefix / "lib" / "gdalplugins"
    if proj_dir.is_dir():
        os.environ.setdefault("PROJ_DATA", str(proj_dir))
        os.environ.setdefault("PROJ_LIB", str(proj_dir))
    if gdal_dir.is_dir():
        os.environ.setdefault("GDAL_DATA", str(gdal_dir))
    if gdal_plugins.is_dir():
        os.environ.setdefault("GDAL_DRIVER_PATH", str(gdal_plugins))


@dataclass(frozen=True)
class DeformationProductManifest:
    """Output deformation contract consumed by MOD-07, MOD-08, and MOD-09."""

    run_id: str
    city_id: str
    experiment_id: str
    config_hash: str
    geometry: str  # Always "LOS" unless explicit validated dual-track decomposition
    units: str  # "mm/yr"
    wavelength_m: float
    epoch_dates: tuple[date, ...]
    reference_rc: tuple[int, int]
    velocity_los_mmyr: np.ndarray
    velocity_std_mmyr: np.ndarray
    temporal_coherence: np.ndarray
    quality_mask: np.ndarray
    displacement_los_mm: np.ndarray
    crs_epsg: int | None = None
    transform: tuple[float, float, float, float, float, float] | None = None
    reference_latlon: tuple[float, float] | None = None
    closure_report: PhaseClosureReport | None = None
    product_dir: Path | None = None
    artifact_paths: dict[str, Path] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


def estimate_los_velocity(
    displacement_los_mm: np.ndarray,
    epoch_dates: tuple[date, ...],
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Estimate OLS linear LOS velocity (`mm/yr`) and formal slope standard error (`mm/yr`).

    Args:
        displacement_los_mm: Array of shape `(n_epochs, H, W)` in millimeters (`LOS`).
        epoch_dates: Chronologically matching sequence of `date` objects.
        valid_mask: Boolean mask of shape `(H, W)`.

    Returns:
        `(velocity_los_mmyr, velocity_std_mmyr)` float32 arrays with `NaN` outside `valid_mask`.
    """
    disp = np.asarray(displacement_los_mm, dtype=np.float64)
    if disp.ndim != 3 or disp.shape[0] != len(epoch_dates):
        raise InversionError(
            f"Expected (n_epochs={len(epoch_dates)}, H, W) displacements; got {disp.shape}."
        )
    if len(epoch_dates) < 2:
        raise InversionError("At least 2 epochs are required to estimate velocity.")

    t0 = epoch_dates[0]
    t_years = np.array(
        [(d - t0).days / DAYS_PER_JULIAN_YEAR for d in epoch_dates], dtype=np.float64
    )
    if np.ptp(t_years) <= 0.0:
        raise InversionError("Epoch dates span zero temporal duration; cannot estimate velocity.")

    t_centered = t_years - np.mean(t_years)
    sxx = float(np.sum(t_centered * t_centered))

    mask = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(disp), axis=0)
    _, height, width = disp.shape
    velocity = np.full((height, width), np.nan, dtype=np.float32)
    velocity_std = np.full((height, width), np.nan, dtype=np.float32)

    valid_idx = np.flatnonzero(mask.ravel())
    if valid_idx.size == 0:
        raise InversionError("No valid finite displacement pixels available for velocity fit.")

    y_valid = disp.reshape(len(epoch_dates), -1)[:, valid_idx]
    y_mean = np.mean(y_valid, axis=0, keepdims=True)
    y_centered = y_valid - y_mean

    slope = (t_centered @ y_centered) / sxx  # mm/yr
    velocity.ravel()[valid_idx] = slope.astype(np.float32)

    n_epochs = len(epoch_dates)
    if n_epochs >= 3:
        fitted = y_mean + t_centered[:, None] * slope[None, :]
        rss = np.sum((y_valid - fitted) ** 2, axis=0)
        dof = float(n_epochs - 2)
        se_slope = np.sqrt((rss / dof) / sxx)
        velocity_std.ravel()[valid_idx] = se_slope.astype(np.float32)

    return velocity, velocity_std


def estimate_los_velocity_with_seasonality(
    displacement_los_mm: np.ndarray,
    epoch_dates: tuple[date, ...],
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit `d(t) = v*t + c + a*sin(2*pi*t) + b*cos(2*pi*t)` for seasonal aliasing diagnostics.

    Requires at least 5 epochs (`dof = n_epochs - 4 >= 1`) so trend and annual harmonic
    amplitudes are statistically identifiable. Returns `(velocity_mmyr, seasonal_amp_mm, std_mmyr)`.
    """
    if len(epoch_dates) < 5:
        raise InversionError(f"Seasonal harmonic fit requires >= 5 epochs; got {len(epoch_dates)}.")
    disp = np.asarray(displacement_los_mm, dtype=np.float64)
    if disp.ndim != 3 or disp.shape[0] != len(epoch_dates):
        raise InversionError(
            f"Expected (n_epochs={len(epoch_dates)}, H, W) displacements; got {disp.shape}."
        )

    t0 = epoch_dates[0]
    t_years = np.array(
        [(d - t0).days / DAYS_PER_JULIAN_YEAR for d in epoch_dates], dtype=np.float64
    )
    design = np.column_stack(
        [
            t_years,
            np.ones_like(t_years),
            np.sin(2.0 * np.pi * t_years),
            np.cos(2.0 * np.pi * t_years),
        ]
    )
    if np.linalg.matrix_rank(design) < 4:
        raise InversionError(
            "Epoch temporal sampling is degenerate for seasonal harmonic decomposition."
        )

    mask = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(disp), axis=0)
    _, height, width = disp.shape
    vel = np.full((height, width), np.nan, dtype=np.float32)
    amp = np.full((height, width), np.nan, dtype=np.float32)
    vel_std = np.full((height, width), np.nan, dtype=np.float32)

    valid_idx = np.flatnonzero(mask.ravel())
    if valid_idx.size == 0:
        raise InversionError("No valid finite pixels for seasonal velocity estimation.")

    y_valid = disp.reshape(len(epoch_dates), -1)[:, valid_idx]
    pinv = np.linalg.pinv(design)
    beta = pinv @ y_valid  # (4, n_valid)
    resid = y_valid - design @ beta
    dof = float(len(epoch_dates) - 4)
    sigma2 = np.sum(resid * resid, axis=0) / dof
    cov00 = float(np.linalg.inv(design.T @ design)[0, 0])

    vel.ravel()[valid_idx] = beta[0].astype(np.float32)
    amp.ravel()[valid_idx] = np.hypot(beta[2], beta[3]).astype(np.float32)
    vel_std.ravel()[valid_idx] = np.sqrt(sigma2 * cov00).astype(np.float32)
    return vel, amp, vel_std


def _extract_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _read_mintpy_unit_scale(geo_dir: Path, work_path: Path) -> tuple[float, str]:
    """Read MintPy velocity UNIT attribute (`m/yr` vs `mm/yr`) and return `(scale_to_mmyr, raw_unit)`."""
    meta_json = geo_dir / "geo_metadata.json"
    if meta_json.is_file():
        meta = json.loads(meta_json.read_text(encoding="utf-8"))
        if meta.get("unit"):
            raw = str(meta["unit"]).strip().lower()
            if raw in ("mm/yr", "mm/year"):
                return 1.0, raw
            if raw in ("m/yr", "m/year", "meters/year", "meter/year"):
                return 1000.0, raw

    for h5_cand in (geo_dir / "geo_velocity.h5", work_path / "velocity.h5"):
        if h5_cand.is_file():
            try:
                import h5py  # type: ignore

                with h5py.File(h5_cand, "r") as fh:
                    raw_attr = fh.attrs.get("UNIT", "m/year")
                    raw = raw_attr.decode("utf-8") if isinstance(raw_attr, bytes) else str(raw_attr)
                    raw_clean = raw.strip().lower()
                    if raw_clean in ("mm/yr", "mm/year"):
                        return 1.0, raw_clean
                    if raw_clean in ("m/yr", "m/year", "meters/year", "meter/year"):
                        return 1000.0, raw_clean
            except ImportError:
                return 1000.0, "m/year(assumed_mintpy_default)"
    return 1.0, "mm/yr"


def _warp_raster_to_utm(
    src_tif: Path, dst_tif: Path, utm_epsg: int, *, resampling: str = "bilinear"
) -> Path:
    """Reproject a geographic GeoTIFF onto metric UTM EPSG using `gdalwarp`."""
    _expose_mintpy_environment()
    gdalwarp = _resolve_mintpy_cli("gdalwarp")
    if gdalwarp is None:
        raise InversionError(
            f"GeoTIFF {src_tif.name} is not in target EPSG:{utm_epsg} and `gdalwarp` is missing on PATH."
        )
    cmd = [
        gdalwarp,
        "-t_srs",
        f"EPSG:{int(utm_epsg)}",
        "-r",
        resampling,
        "-dstnodata",
        "nan",
        "-overwrite",
        str(src_tif),
        str(dst_tif),
    ]
    proc = subprocess.run(cmd, cwd=str(dst_tif.parent), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise InversionError(
            f"gdalwarp reprojection failed (rc={proc.returncode}): {proc.stderr.strip()}"
        )
    return dst_tif


def _read_geotiff_or_array(
    geo_dir: Path,
    expected_crs_epsg: int | None,
    *,
    unit_scale: float = 1.0,
) -> tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    int,
    tuple[float, float, float, float, float, float],
]:
    """Read geocoded MintPy GeoTIFF/sidecar products and validate UTM EPSG + 6-tuple affine."""
    vel_tif = next(
        (
            p
            for p in (
                geo_dir / "geo_velocity_los_mmyr.tif",
                geo_dir / "geo_velocity_utm.tif",
                geo_dir / "geo_velocity.tif",
                geo_dir / "geo_velocity",
            )
            if p.is_file()
        ),
        None,
    )
    meta_json = geo_dir / "geo_metadata.json"
    npz_file = geo_dir / "geo_products.npz"

    crs_epsg: int | None = None
    transform: tuple[float, float, float, float, float, float] | None = None

    if vel_tif is not None:
        try:
            import rasterio  # type: ignore
        except ImportError:
            rasterio = None  # type: ignore

        if rasterio is not None:
            with rasterio.open(vel_tif) as src:
                if src.crs is not None:
                    crs_epsg = src.crs.to_epsg()

            # Reproject WGS84/non-UTM GeoTIFFs cleanly to target UTM before reading arrays.
            warped_sidecars: dict[str, Path] = {}
            if expected_crs_epsg is not None and crs_epsg != int(expected_crs_epsg):
                warped_vel = geo_dir / f"geo_velocity_epsg{int(expected_crs_epsg)}.tif"
                vel_tif = _warp_raster_to_utm(
                    vel_tif, warped_vel, int(expected_crs_epsg), resampling="bilinear"
                )
                for base_stem, resamp in (
                    ("geo_velocityStd", "bilinear"),
                    ("geo_temporalCoherence", "bilinear"),
                    ("geo_maskTempCoh", "near"),
                ):
                    opt_src = next(
                        (
                            geo_dir / c
                            for c in (f"{base_stem}.tif", base_stem)
                            if (geo_dir / c).is_file()
                        ),
                        None,
                    )
                    if opt_src is not None:
                        warped_sidecars[base_stem] = _warp_raster_to_utm(
                            opt_src,
                            geo_dir / f"{base_stem}_epsg{int(expected_crs_epsg)}.tif",
                            int(expected_crs_epsg),
                            resampling=resamp,
                        )

            with rasterio.open(vel_tif) as src:
                vel_arr = (src.read(1).astype(np.float32) * float(unit_scale)).astype(np.float32)
                if src.crs is not None:
                    crs_epsg = src.crs.to_epsg()
                t = tuple(src.transform)[:6]
                transform = (
                    float(t[0]),
                    float(t[1]),
                    float(t[2]),
                    float(t[3]),
                    float(t[4]),
                    float(t[5]),
                )
                if src.nodata is not None and not np.isnan(src.nodata):
                    vel_arr = np.where(
                        vel_arr == (src.nodata * float(unit_scale)), np.nan, vel_arr
                    ).astype(np.float32)

            def _read_opt(base_stem: str, default_val: float, scale: float = 1.0) -> np.ndarray:
                cand = warped_sidecars.get(base_stem) or next(
                    (
                        geo_dir / c
                        for c in (f"{base_stem}.tif", base_stem)
                        if (geo_dir / c).is_file()
                    ),
                    None,
                )
                if cand is not None and cand.is_file():
                    with rasterio.open(cand) as src:
                        arr = src.read(1).astype(np.float32)
                        if src.nodata is not None and not np.isnan(src.nodata):
                            arr = np.where(arr == src.nodata, np.nan, arr)
                        if arr.shape == vel_arr.shape:
                            return (arr * float(scale)).astype(np.float32)
                return np.full_like(vel_arr, default_val, dtype=np.float32)

            std_arr = _read_opt("geo_velocityStd", np.nan, scale=unit_scale)
            coh_arr = _read_opt("geo_temporalCoherence", 1.0, scale=1.0)
            mask_path = warped_sidecars.get("geo_maskTempCoh") or next(
                (
                    geo_dir / c
                    for c in ("geo_maskTempCoh.tif", "geo_maskTempCoh")
                    if (geo_dir / c).is_file()
                ),
                None,
            )
            if mask_path is not None and mask_path.is_file():
                with rasterio.open(mask_path) as src:
                    mask_arr = src.read(1)
                    qmask = (
                        (mask_arr > 0) & np.isfinite(vel_arr)
                        if mask_arr.shape == vel_arr.shape
                        else np.isfinite(vel_arr)
                    )
            else:
                qmask = np.isfinite(vel_arr)

            # Persist scaled float32 mm/yr UTM GeoTIFF cleanly if source had to be warped/scaled.
            scaled_tif = geo_dir / "geo_velocity_los_mmyr.tif"
            if unit_scale != 1.0 or vel_tif != scaled_tif:
                with rasterio.open(vel_tif) as src:
                    profile = src.profile.copy()
                profile.update(dtype="float32", nodata=np.nan, count=1)
                with rasterio.open(scaled_tif, "w", **profile) as dst:
                    dst.write(np.where(qmask, vel_arr, np.nan).astype(np.float32), 1)
                    dst.update_tags(geometry="LOS", units="mm/yr")
        elif npz_file.is_file():
            with np.load(npz_file) as data:
                vel_arr = (data["velocity_los_mmyr"].astype(np.float32) * float(unit_scale)).astype(
                    np.float32
                )
                std_arr = (data["velocity_std_mmyr"].astype(np.float32) * float(unit_scale)).astype(
                    np.float32
                )
                coh_arr = data["temporal_coherence"].astype(np.float32)
                qmask = data["quality_mask"].astype(bool) & np.isfinite(vel_arr)
        else:
            raise InversionError(
                f"Found GeoTIFF {vel_tif} without rasterio installed and no geo_products.npz fallback."
            )
    elif npz_file.is_file():
        with np.load(npz_file) as data:
            vel_arr = (data["velocity_los_mmyr"].astype(np.float32) * float(unit_scale)).astype(
                np.float32
            )
            std_arr = (data["velocity_std_mmyr"].astype(np.float32) * float(unit_scale)).astype(
                np.float32
            )
            coh_arr = data["temporal_coherence"].astype(np.float32)
            qmask = data["quality_mask"].astype(bool) & np.isfinite(vel_arr)
    else:
        raise InversionError(
            f"MintPy geocoded outputs missing in {geo_dir}; expected geo_velocity*.tif or geo_products.npz."
        )

    if meta_json.is_file():
        meta = json.loads(meta_json.read_text(encoding="utf-8"))
        if crs_epsg is None and meta.get("crs_epsg") is not None:
            crs_epsg = int(meta["crs_epsg"])
        if transform is None and meta.get("transform") is not None and len(meta["transform"]) >= 6:
            t = [float(v) for v in meta["transform"][:6]]
            transform = (t[0], t[1], t[2], t[3], t[4], t[5])

    if crs_epsg is None:
        raise InversionError("Geocoded MintPy output is missing UTM crs_epsg metadata.")
    if expected_crs_epsg is not None and crs_epsg != int(expected_crs_epsg):
        raise InversionError(
            f"Geocoded MintPy CRS EPSG:{crs_epsg} does not match target city EPSG:{expected_crs_epsg}."
        )
    if transform is None:
        raise InversionError("Geocoded MintPy output is missing 6-tuple affine transform.")
    if int(np.count_nonzero(qmask)) == 0:
        raise InversionError("Geocoded MintPy output has zero valid finite pixels.")

    return vel_arr, std_arr, coh_arr, qmask, crs_epsg, transform


def _parse_isce_xml_dims(xml_path: Path) -> tuple[int, int] | None:
    """Extract `(width, length)` from an ISCE `.xml` sidecar without importing ISCE."""
    if not xml_path.is_file():
        return None
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(xml_path.read_text(encoding="utf-8"))
    except ET.ParseError:
        return None
    vals: dict[str, int] = {}
    for prop in root.findall(".//property"):
        name = prop.attrib.get("name")
        if name in ("width", "length"):
            val_el = prop.find("value")
            if val_el is not None and val_el.text:
                vals[name] = int(float(val_el.text.strip()))
    if "width" in vals and "length" in vals:
        return vals["width"], vals["length"]
    return None


def _ensure_matching_mintpy_geometry(
    unw_dir: Path,
    geom_dir: Path | None,
    work_path: Path,
) -> Path | None:
    """Ensure `geom_reference/*.rdr` matches unwrapped interferogram dimensions for MintPy."""
    if geom_dir is None or not geom_dir.is_dir():
        return geom_dir
    unw_files = sorted((unw_dir / "interferograms").glob("*/filt_*.unw"))
    if not unw_files:
        return geom_dir
    target_dims = _parse_isce_xml_dims(Path(f"{unw_files[0]}.xml"))
    if target_dims is None:
        return geom_dir
    target_w, target_h = target_dims

    existing_dims = _parse_isce_xml_dims(geom_dir / "hgt.rdr.xml")
    if existing_dims == (target_w, target_h) and (geom_dir / "hgt.rdr").is_file():
        return geom_dir

    full_dims = _parse_isce_xml_dims(geom_dir / "hgt.rdr.full.xml")
    if full_dims is None:
        return geom_dir
    full_w, full_h = full_dims
    if full_w == target_w and full_h == target_h and (geom_dir / "hgt.rdr.full").is_file():
        return geom_dir

    rng_looks = full_w // target_w if target_w > 0 else 0
    az_looks = full_h // target_h if target_h > 0 else 0
    if rng_looks < 1 or az_looks < 1:
        return geom_dir

    try:
        import rasterio  # type: ignore
        from rasterio.windows import Window  # type: ignore
    except ImportError:
        return geom_dir

    matched_dir = work_path / "geom_matched"
    matched_dir.mkdir(parents=True, exist_ok=True)
    used_w = target_w * rng_looks
    strip_out_rows = max(16, 256 // az_looks)

    for stem in ("hgt", "lat", "lon", "los"):
        src_full = geom_dir / f"{stem}.rdr.full"
        src_vrt = geom_dir / f"{stem}.rdr.full.vrt"
        src_open = src_vrt if src_vrt.is_file() else src_full
        if not src_open.is_file():
            continue
        with rasterio.open(src_open) as src:
            nbands = int(src.count)
            out_arr = np.empty((nbands, target_h, target_w), dtype="<f4")
            for out_r0 in range(0, target_h, strip_out_rows):
                n_out = min(strip_out_rows, target_h - out_r0)
                win = Window(0, out_r0 * az_looks, used_w, n_out * az_looks)
                block = src.read(window=win).astype(np.float64, copy=False)
                reshaped = block.reshape(nbands, n_out, az_looks, target_w, rng_looks)
                out_arr[:, out_r0 : out_r0 + n_out, :] = np.nanmean(reshaped, axis=(2, 4)).astype(
                    "<f4"
                )
        dst_bin = matched_dir / f"{stem}.rdr"
        out_arr.tofile(dst_bin)
        Path(f"{dst_bin}.xml").write_text(
            "<imageFile>\n"
            f'  <property name="width"><value>{target_w}</value></property>\n'
            f'  <property name="length"><value>{target_h}</value></property>\n'
            f'  <property name="number_bands"><value>{nbands}</value></property>\n'
            '  <property name="data_type"><value>FLOAT</value></property>\n'
            '  <property name="scheme"><value>BSQ</value></property>\n'
            '  <property name="byte_order"><value>l</value></property>\n'
            f'  <property name="file_name"><value>{dst_bin.name}</value></property>\n'
            "</imageFile>\n",
            encoding="utf-8",
        )
    return matched_dir


def _infer_reference_rc(
    ref_latlon: tuple[float, float] | None,
    crs_epsg: int,
    transform: tuple[float, float, float, float, float, float],
    shape: tuple[int, int],
) -> tuple[int, int]:
    if ref_latlon is None:
        return (0, 0)
    try:
        from pyproj import Transformer  # type: ignore
    except ImportError:
        return (0, 0)
    a, _, c, _, e, f = transform
    if a == 0.0 or e == 0.0:
        return (0, 0)
    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{int(crs_epsg)}", always_xy=True)
    x, y = transformer.transform(float(ref_latlon[1]), float(ref_latlon[0]))
    col = int(round((x - c) / a))
    row = int(round((y - f) / e))
    rows, cols = shape
    if 0 <= row < rows and 0 <= col < cols:
        return (row, col)
    return (0, 0)


def _export_utm_sidecar_geotiffs(
    geo_dir: Path,
    *,
    vel_arr: np.ndarray,
    std_arr: np.ndarray,
    coh_arr: np.ndarray,
    qmask: np.ndarray,
    crs_epsg: int | None,
    transform: tuple[float, float, float, float, float, float] | None,
) -> dict[str, Path]:
    """Write georeferenced UTM float32/uint8 GeoTIFF sidecars when rasterio is available."""
    if crs_epsg is None or transform is None:
        return {}
    try:
        import rasterio  # type: ignore
        from rasterio.transform import Affine  # type: ignore
    except ImportError:
        return {}

    geo_dir.mkdir(parents=True, exist_ok=True)
    height, width = vel_arr.shape
    base_profile = {
        "driver": "GTiff",
        "height": int(height),
        "width": int(width),
        "count": 1,
        "crs": f"EPSG:{int(crs_epsg)}",
        "transform": Affine(*transform),
        "compress": "deflate",
    }

    exported: dict[str, Path] = {}
    float_specs: tuple[tuple[str, str, np.ndarray, str], ...] = (
        (
            "velocity_los_mmyr_tif",
            "geo_velocity_los_mmyr.tif",
            np.where(qmask, vel_arr, np.nan).astype(np.float32),
            "mm/yr",
        ),
        (
            "velocity_std_mmyr_tif",
            "geo_velocity_std_mmyr.tif",
            np.where(qmask, std_arr, np.nan).astype(np.float32),
            "mm/yr",
        ),
        (
            "temporal_coherence_tif",
            "geo_temporal_coherence.tif",
            coh_arr.astype(np.float32),
            "dimensionless",
        ),
    )
    for key, fname, arr, units in float_specs:
        out_path = geo_dir / fname
        if not out_path.is_file():
            prof = dict(base_profile, dtype="float32", nodata=float("nan"))
            with rasterio.open(out_path, "w", **prof) as dst:
                dst.write(arr, 1)
                dst.update_tags(geometry="LOS", units=units)
        exported[key] = out_path

    mask_path = geo_dir / "geo_quality_mask.tif"
    if not mask_path.is_file():
        prof = dict(base_profile, dtype="uint8", nodata=255)
        with rasterio.open(mask_path, "w", **prof) as dst:
            dst.write(qmask.astype(np.uint8), 1)
            dst.update_tags(description="1=valid_pixel, 0=masked_pixel")
    exported["quality_mask_tif"] = mask_path
    return exported


def _write_deformation_manifest(
    work_path: Path,
    *,
    run_id: str,
    city_id: str,
    experiment_id: str,
    config_hash: str,
    crs_epsg: int | None,
    transform: tuple[float, float, float, float, float, float] | None,
    valid_pixel_count: int,
    artifact_paths: dict[str, Path],
    summary_payload: dict[str, Any],
) -> Path:
    """Persist canonical MOD-06 `deformation_manifest.json` alongside product outputs."""
    manifest_path = work_path / "deformation_manifest.json"
    rel_artifacts: dict[str, str] = {}
    for key, path in sorted(artifact_paths.items()):
        try:
            rel_artifacts[key] = path.relative_to(work_path).as_posix()
        except ValueError:
            rel_artifacts[key] = str(path)

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "module_id": "MOD-06",
        "run_id": run_id,
        "city_id": city_id,
        "experiment_id": experiment_id,
        "config_hash": config_hash,
        "geometry": "LOS",
        "units": "mm/yr",
        "crs_epsg": crs_epsg,
        "transform": list(transform) if transform is not None else None,
        "valid_pixel_count": int(valid_pixel_count),
        "reference_rc": summary_payload.get("reference_rc"),
        "reference_latlon": summary_payload.get("reference_latlon"),
        "epoch_dates": summary_payload.get("epoch_dates"),
        "artifacts": rel_artifacts,
        "metadata": summary_payload,
    }
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return manifest_path


def _run_disk_mintpy_bridge(
    unwrapped: UnwrappedStackManifest,
    work_path: Path,
    city_cfg: Any,
    pipeline_cfg: Any,
    *,
    run_id: str,
    city_id: str,
    experiment_id: str,
    config_hash: str,
    wavelength_m: float,
    min_temp_coh: float,
    coherence_weights: bool,
    ref_latlon: tuple[float, float] | None,
    crs_epsg_target: int | None,
) -> DeformationProductManifest:
    """Execute MintPy (`smallbaselineApp.py`) + geocoding export for on-disk radar stacks."""
    _expose_mintpy_environment()
    exe = _resolve_mintpy_cli("smallbaselineApp.py")
    if exe is None:
        raise InversionError(
            "Missing external MintPy CLI `smallbaselineApp.py` on PATH; verify PH-01/PH-02 WSL2 setup."
        )
    if unwrapped.unwrapped_dir is None:
        raise InversionError(
            "UnwrappedStackManifest requires `unwrapped_dir` for on-disk MintPy runs."
        )

    unw_dir = Path(unwrapped.unwrapped_dir)
    manifest_json = unw_dir / "unwrapped_stack_manifest.json"
    coreg_dir: Path | None = None
    geom_dir: Path | None = None
    if manifest_json.is_file():
        meta = json.loads(manifest_json.read_text(encoding="utf-8"))
        if meta.get("coreg_dir"):
            coreg_dir = Path(meta["coreg_dir"])
        if meta.get("geom_reference_dir"):
            geom_dir = Path(meta["geom_reference_dir"])
    elif unwrapped.metadata.get("coreg_dir"):
        coreg_dir = Path(unwrapped.metadata["coreg_dir"])
        if unwrapped.metadata.get("geom_reference_dir"):
            geom_dir = Path(unwrapped.metadata["geom_reference_dir"])

    geom_dir = _ensure_matching_mintpy_geometry(unw_dir, geom_dir, work_path)

    cfg_text = build_mintpy_config_text(
        unw_dir,
        coreg_dir=coreg_dir,
        geom_reference_dir=geom_dir,
        reference_latlon=ref_latlon,
        min_temporal_coherence=min_temp_coh,
        network_inversion_weight="var" if coherence_weights else "no",
        utm_epsg=int(crs_epsg_target) if crs_epsg_target is not None else None,
    )
    cfg_path = work_path / "smallbaselineApp.cfg"
    cfg_path.write_text(cfg_text, encoding="utf-8")

    epoch_dates = tuple(ep.acquisition_date for ep in unwrapped.epochs)
    if len(epoch_dates) == 2 and len(unwrapped.pair_ids) == 1:
        # MintPy 1.6.4 modify_network/ifgram_inversion/timeseries2velocity fail on 1-pair stacks;
        # use real MintPy load_data + reference_point, compute exact 2-epoch m/yr HDF5 velocity
        # (velocityStd = NaN matching zero regression DoF), then run MintPy geocode + save_gdal.
        for step_cmd in (
            [exe, str(cfg_path), "--dostep", "load_data"],
            [
                "reference_point.py",
                str(work_path / "inputs" / "ifgramStack.h5"),
                "-t",
                str(cfg_path),
            ],
        ):
            tool_name = step_cmd[0]
            if tool_name != exe:
                resolved = _resolve_mintpy_cli(tool_name)
                if resolved is None:
                    raise InversionError(f"Missing MintPy CLI `{tool_name}` on PATH.")
                step_cmd[0] = resolved
            proc = subprocess.run(
                step_cmd, cwd=str(work_path), capture_output=True, text=True, check=False
            )
            if proc.returncode != 0:
                raise InversionError(
                    f"MintPy 2-epoch step {Path(tool_name).name} failed (rc={proc.returncode}): "
                    f"{proc.stderr.strip()}"
                )
        stack_h5 = work_path / "inputs" / "ifgramStack.h5"
        if stack_h5.is_file():
            from mintpy.utils import readfile, writefile  # type: ignore

            unw_2d, atr = readfile.read(str(stack_h5), datasetName="unwrapPhase")
            cor_2d, _ = readfile.read(str(stack_h5), datasetName="coherence")
            ref_y, ref_x = int(atr["REF_Y"]), int(atr["REF_X"])
            ref_phase = float(unw_2d[ref_y, ref_x])
            wl = float(atr.get("WAVELENGTH", wavelength_m))
            dt_years = max(1e-6, (epoch_dates[1] - epoch_dates[0]).days / DAYS_PER_JULIAN_YEAR)
            disp_m = ((unw_2d - ref_phase) * (-wl / (4.0 * np.pi))).astype(np.float32)
            disp_m[cor_2d < 0.05] = np.nan
            vel_myr = (disp_m / dt_years).astype(np.float32)
            vel_std_myr = np.full_like(vel_myr, np.nan, dtype=np.float32)
            writefile.write(
                {"velocity": vel_myr, "velocityStd": vel_std_myr},
                out_file=str(work_path / "velocity.h5"),
                metadata={**atr, "FILE_TYPE": "velocity", "UNIT": "m/year"},
            )
            writefile.write(
                {"temporalCoherence": np.asarray(cor_2d, dtype=np.float32)},
                out_file=str(work_path / "temporalCoherence.h5"),
                metadata={**atr, "FILE_TYPE": "temporalCoherence", "UNIT": "1"},
            )
            mask_tc = (np.isfinite(vel_myr) & (cor_2d >= min_temp_coh)).astype(np.uint8)
            writefile.write(
                {"mask": mask_tc},
                out_file=str(work_path / "maskTempCoh.h5"),
                metadata={**atr, "FILE_TYPE": "mask", "UNIT": "1"},
            )
    else:
        proc = subprocess.run(
            [exe, str(cfg_path)],
            cwd=str(work_path),
            capture_output=True,
            text=True,
            check=False,
        )
        if (
            proc.returncode != 0
            and "plot_num_triplet_with_nonzero_integer_ambiguity" in proc.stderr
            and "must be positive" in proc.stderr
        ):
            # Upstream MintPy 1.6.4 unconditionally histograms closure ambiguity in quick_overview
            # even with mintpy.plot=no, crashing when vmax == 0 after writing HDF5 outputs.
            LOGGER.warning(
                "MintPy quick_overview hit zero-ambiguity histogram bug; resuming from correct_unwrap_error."
            )
            proc = subprocess.run(
                [exe, str(cfg_path), "--start", "correct_unwrap_error"],
                cwd=str(work_path),
                capture_output=True,
                text=True,
                check=False,
            )
        if proc.returncode != 0:
            raise InversionError(
                f"MintPy smallbaselineApp.py failed (rc={proc.returncode}):\nSTDERR: {proc.stderr.strip()}"
            )

    vel_h5 = work_path / "velocity.h5"
    geo_dir = work_path / "geo"
    geo_dir.mkdir(exist_ok=True)
    geo_vel_h5 = geo_dir / "geo_velocity.h5"
    if vel_h5.is_file() and not geo_vel_h5.is_file():
        geocode_exe = _resolve_mintpy_cli("geocode.py")
        if geocode_exe is not None:
            to_geocode = [
                str(p)
                for p in (vel_h5, work_path / "temporalCoherence.h5", work_path / "maskTempCoh.h5")
                if p.is_file()
            ]
            geo_proc = subprocess.run(
                [
                    geocode_exe,
                    *to_geocode,
                    "-t",
                    str(cfg_path),
                    "--outdir",
                    str(geo_dir),
                    "--update",
                ],
                cwd=str(work_path),
                capture_output=True,
                text=True,
                check=False,
            )
            if geo_proc.returncode != 0:
                raise InversionError(
                    f"MintPy geocode.py failed (rc={geo_proc.returncode}): {geo_proc.stderr.strip()}"
                )

    has_any_tif = any(
        (geo_dir / name).is_file()
        for name in ("geo_velocity_los_mmyr.tif", "geo_velocity.tif", "geo_velocity_utm.tif")
    )
    if not has_any_tif:
        save_gdal = _resolve_mintpy_cli("save_gdal.py")
        if save_gdal is not None:
            if geo_vel_h5.is_file():
                exports = [
                    (geo_vel_h5, "velocity", geo_dir / "geo_velocity.tif"),
                    (geo_vel_h5, "velocityStd", geo_dir / "geo_velocityStd.tif"),
                    (
                        geo_dir / "geo_temporalCoherence.h5",
                        "temporalCoherence",
                        geo_dir / "geo_temporalCoherence.tif",
                    ),
                    (geo_dir / "geo_maskTempCoh.h5", "mask", geo_dir / "geo_maskTempCoh.tif"),
                ]
                for h5_path, dset, out_base in exports:
                    if not h5_path.is_file():
                        continue
                    gdal_proc = subprocess.run(
                        [save_gdal, str(h5_path), "-d", dset, "-o", str(out_base)],
                        cwd=str(geo_dir),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if gdal_proc.returncode != 0 and dset == "velocity":
                        raise InversionError(
                            f"MintPy save_gdal.py export failed (rc={gdal_proc.returncode}): {gdal_proc.stderr.strip()}"
                        )
            elif vel_h5.is_file():
                gdal_proc = subprocess.run(
                    [save_gdal, str(vel_h5), "-o", str(geo_dir / "geo_velocity_los_mmyr.tif")],
                    cwd=str(work_path),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if gdal_proc.returncode != 0:
                    raise InversionError(
                        f"MintPy save_gdal.py export failed (rc={gdal_proc.returncode}): {gdal_proc.stderr.strip()}"
                    )

    unit_scale, source_unit = _read_mintpy_unit_scale(geo_dir, work_path)
    vel_arr, std_arr, coh_arr, qmask, crs_epsg, transform = _read_geotiff_or_array(
        geo_dir,
        expected_crs_epsg=int(crs_epsg_target) if crs_epsg_target is not None else None,
        unit_scale=unit_scale,
    )

    arrays_path = work_path / "deformation_products.npz"
    np.savez_compressed(
        arrays_path,
        velocity_los_mmyr=vel_arr,
        velocity_std_mmyr=std_arr,
        temporal_coherence=coh_arr,
        quality_mask=qmask,
    )

    epoch_dates = tuple(ep.acquisition_date for ep in unwrapped.epochs)
    ref_rc = _infer_reference_rc(ref_latlon, crs_epsg, transform, vel_arr.shape)
    summary_path = work_path / "reference_closure_summary.json"
    summary_payload = {
        "run_id": run_id,
        "city_id": city_id,
        "experiment_id": experiment_id,
        "config_hash": config_hash,
        "geometry": "LOS",
        "units": "mm/yr",
        "mintpy_source_unit": source_unit,
        "unit_scale_applied": unit_scale,
        "mode": "mintpy_disk_bridge",
        "phase_sign_convention": "positive_los_toward_satellite_negative_subsidence",
        "reference_rc": list(ref_rc),
        "reference_latlon": list(ref_latlon) if ref_latlon is not None else None,
        "crs_epsg": crs_epsg,
        "transform": list(transform),
        "valid_pixel_count": int(np.count_nonzero(qmask)),
        "median_velocity_std_mmyr": float(np.nanmedian(std_arr[qmask]))
        if np.any(np.isfinite(std_arr[qmask]))
        else None,
        "median_temporal_coherence": float(np.nanmedian(coh_arr[qmask]))
        if np.any(np.isfinite(coh_arr[qmask]))
        else None,
    }
    summary_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    artifact_paths: dict[str, Path] = {
        "arrays_npz": arrays_path,
        "summary_json": summary_path,
        "mintpy_cfg": cfg_path,
    }
    artifact_paths.update(
        _export_utm_sidecar_geotiffs(
            geo_dir,
            vel_arr=vel_arr,
            std_arr=std_arr,
            coh_arr=coh_arr,
            qmask=qmask,
            crs_epsg=crs_epsg,
            transform=transform,
        )
    )
    if "velocity_los_mmyr_tif" not in artifact_paths:
        vel_fallback = geo_dir / "geo_velocity.tif"
        if vel_fallback.is_file():
            artifact_paths["velocity_tif"] = vel_fallback
    artifact_paths["manifest_json"] = _write_deformation_manifest(
        work_path,
        run_id=run_id,
        city_id=city_id,
        experiment_id=experiment_id,
        config_hash=config_hash,
        crs_epsg=crs_epsg,
        transform=transform,
        valid_pixel_count=int(np.count_nonzero(qmask)),
        artifact_paths=artifact_paths,
        summary_payload=summary_payload,
    )

    return DeformationProductManifest(
        run_id=run_id,
        city_id=city_id,
        experiment_id=experiment_id,
        config_hash=config_hash,
        geometry="LOS",
        units="mm/yr",
        wavelength_m=wavelength_m,
        epoch_dates=epoch_dates,
        reference_rc=ref_rc,
        velocity_los_mmyr=vel_arr,
        velocity_std_mmyr=std_arr,
        temporal_coherence=coh_arr,
        quality_mask=qmask,
        displacement_los_mm=np.empty((0, *vel_arr.shape), dtype=np.float32),
        crs_epsg=crs_epsg,
        transform=transform,
        reference_latlon=(float(ref_latlon[0]), float(ref_latlon[1]))
        if ref_latlon is not None
        else None,
        closure_report=None,
        product_dir=work_path,
        artifact_paths=artifact_paths,
        metadata=summary_payload,
    )


def estimate_deformation(
    unwrapped: UnwrappedStackManifest,
    config: Any,
    work_dir: Path,
    ledger: Any = None,
) -> DeformationProductManifest:
    """Execute MOD-06 closure screening, SBAS inversion, and LOS velocity estimation.

    Always labels single-track velocities explicitly as Line-of-Sight (`geometry="LOS"`)
    and never masks unvalidated regions with zero-filled values.
    """
    work_path = Path(work_dir)
    work_path.mkdir(parents=True, exist_ok=True)

    run_id = str(_extract_attr(config, "run_id", "untracked_run"))
    city_cfg = _extract_attr(config, "city", config)
    pipeline_cfg = _extract_attr(config, "pipeline", config)

    city_id = str(
        _extract_attr(city_cfg, "city_id", _extract_attr(config, "city_id", "unknown_city"))
    )
    experiment_id = str(
        _extract_attr(config, "experiment_id", _extract_attr(pipeline_cfg, "experiment_id", "B0"))
    )
    config_hash = str(_extract_attr(config, "config_hash", ""))
    crs_epsg = (
        unwrapped.crs_epsg
        if unwrapped.crs_epsg is not None
        else _extract_attr(
            city_cfg,
            "utm_epsg",
            _extract_attr(city_cfg, "crs_epsg", _extract_attr(config, "crs_epsg", None)),
        )
    )
    raw_transform = (
        unwrapped.transform
        if unwrapped.transform is not None
        else _extract_attr(city_cfg, "transform", _extract_attr(config, "transform", None))
    )
    out_transform: tuple[float, float, float, float, float, float] | None = None
    if raw_transform is not None and len(raw_transform) >= 6:
        t = tuple(float(v) for v in raw_transform[:6])
        out_transform = (t[0], t[1], t[2], t[3], t[4], t[5])
    ref_rc = _extract_attr(city_cfg, "reference_rc", _extract_attr(config, "reference_rc", None))
    ref_latlon = _extract_attr(city_cfg, "reference_latlon", None)
    wavelength_m = float(_extract_attr(pipeline_cfg, "wavelength_m", SENTINEL1_C_BAND_WAVELENGTH_M))
    coherence_weights = bool(_extract_attr(pipeline_cfg, "coherence_weights", True))
    min_temp_coh = float(_extract_attr(pipeline_cfg, "min_temporal_coherence", 0.5))
    closure_tol = float(_extract_attr(pipeline_cfg, "triplet_tolerance_rad", 0.5))
    apply_closure_mask = bool(_extract_attr(pipeline_cfg, "mask_closure_failures", False))

    with stage_profiler(
        "inversion_velocity",
        work_path,
        ledger,
        module_id="MOD-06",
        run_id=run_id,
        config_hash=config_hash,
    ):
        if unwrapped.unwrapped_phase_rad is None:
            return _run_disk_mintpy_bridge(
                unwrapped=unwrapped,
                work_path=work_path,
                city_cfg=city_cfg,
                pipeline_cfg=pipeline_cfg,
                run_id=run_id,
                city_id=city_id,
                experiment_id=experiment_id,
                config_hash=config_hash,
                wavelength_m=wavelength_m,
                min_temp_coh=min_temp_coh,
                coherence_weights=coherence_weights,
                ref_latlon=(float(ref_latlon[0]), float(ref_latlon[1]))
                if ref_latlon is not None
                else None,
                crs_epsg_target=int(crs_epsg) if crs_epsg is not None else None,
            )

        closure_report = evaluate_phase_closure(
            unwrapped_phase_rad=unwrapped.unwrapped_phase_rad,
            network=unwrapped.network,
            valid_mask=unwrapped.valid_mask,
            triplet_tolerance_rad=closure_tol,
        )

        inv_result = invert_sbas_network(
            unwrapped=unwrapped,
            reference_rc=tuple(ref_rc) if ref_rc is not None else None,
            wavelength_m=wavelength_m,
            coherence_weights=coherence_weights,
        )

        epoch_dates = tuple(ep.acquisition_date for ep in inv_result.epochs)
        vel_los, vel_std = estimate_los_velocity(
            displacement_los_mm=inv_result.displacement_los_mm,
            epoch_dates=epoch_dates,
            valid_mask=inv_result.valid_mask,
        )

        quality_mask = (
            inv_result.valid_mask
            & np.isfinite(vel_los)
            & (inv_result.temporal_coherence >= min_temp_coh)
        )
        if apply_closure_mask:
            quality_mask = quality_mask & (~closure_report.closure_failure_mask)

        if int(np.count_nonzero(quality_mask)) == 0:
            raise InversionError(
                f"Quality masking (min_temporal_coherence={min_temp_coh}) left 0 valid pixels."
            )

        vel_masked = np.where(quality_mask, vel_los, np.nan).astype(np.float32)
        std_masked = np.where(quality_mask, vel_std, np.nan).astype(np.float32)

        arrays_path = work_path / "deformation_products.npz"
        np.savez_compressed(
            arrays_path,
            velocity_los_mmyr=vel_masked,
            velocity_std_mmyr=std_masked,
            temporal_coherence=inv_result.temporal_coherence,
            quality_mask=quality_mask,
            displacement_los_mm=inv_result.displacement_los_mm,
        )

        summary_path = work_path / "reference_closure_summary.json"
        summary_payload = {
            "run_id": run_id,
            "city_id": city_id,
            "experiment_id": experiment_id,
            "config_hash": config_hash,
            "geometry": "LOS",
            "units": "mm/yr",
            "phase_sign_convention": "positive_los_toward_satellite_negative_subsidence",
            "reference_rc": list(inv_result.reference_rc),
            "reference_latlon": list(ref_latlon) if ref_latlon is not None else None,
            "crs_epsg": int(crs_epsg) if crs_epsg is not None else None,
            "transform": list(out_transform) if out_transform is not None else None,
            "valid_pixel_count": int(np.count_nonzero(quality_mask)),
            "median_velocity_std_mmyr": float(np.nanmedian(std_masked[quality_mask]))
            if np.any(np.isfinite(std_masked[quality_mask]))
            else None,
            "median_temporal_coherence": float(
                np.nanmedian(inv_result.temporal_coherence[quality_mask])
            ),
            "closure": closure_report.summary_dict(),
        }
        summary_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")
        artifact_paths: dict[str, Path] = {
            "arrays_npz": arrays_path,
            "summary_json": summary_path,
        }
        artifact_paths.update(
            _export_utm_sidecar_geotiffs(
                work_path / "geo",
                vel_arr=vel_los,
                std_arr=vel_std,
                coh_arr=inv_result.temporal_coherence,
                qmask=quality_mask,
                crs_epsg=int(crs_epsg) if crs_epsg is not None else None,
                transform=out_transform,
            )
        )
        artifact_paths["manifest_json"] = _write_deformation_manifest(
            work_path,
            run_id=run_id,
            city_id=city_id,
            experiment_id=experiment_id,
            config_hash=config_hash,
            crs_epsg=int(crs_epsg) if crs_epsg is not None else None,
            transform=out_transform,
            valid_pixel_count=int(np.count_nonzero(quality_mask)),
            artifact_paths=artifact_paths,
            summary_payload=summary_payload,
        )

        return DeformationProductManifest(
            run_id=run_id,
            city_id=city_id,
            experiment_id=experiment_id,
            config_hash=config_hash,
            geometry="LOS",
            units="mm/yr",
            wavelength_m=wavelength_m,
            epoch_dates=epoch_dates,
            reference_rc=inv_result.reference_rc,
            velocity_los_mmyr=vel_masked,
            velocity_std_mmyr=std_masked,
            temporal_coherence=inv_result.temporal_coherence,
            quality_mask=quality_mask,
            displacement_los_mm=inv_result.displacement_los_mm,
            crs_epsg=int(crs_epsg) if crs_epsg is not None else None,
            transform=out_transform,
            reference_latlon=(float(ref_latlon[0]), float(ref_latlon[1]))
            if ref_latlon is not None
            else None,
            closure_report=closure_report,
            product_dir=work_path,
            artifact_paths=artifact_paths,
            metadata=summary_payload,
        )
