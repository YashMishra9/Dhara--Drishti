"""Differential interferogram generation, multilooking, coherence, and masking (MOD-05).

Provides CPU-first array operations on deterministic SLC/phase stacks alongside
sub-process command builders for ISCE2/GMTSAR differential interferogram wrappers.
"""

from __future__ import annotations

import logging
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from dhara_drishti.interferometry.network import PairNetwork

LOGGER = logging.getLogger("dhara_drishti.interferometry.ifg")


class InterferogramError(RuntimeError):
    """Raised when interferogram formation or coherence masking fails."""


@dataclass(frozen=True)
class InterferogramStack:
    """In-memory or staged stack of wrapped differential interferograms and coherence."""

    pair_ids: tuple[str, ...]
    wrapped_phase_rad: np.ndarray  # shape: (n_pairs, height, width), values in [-pi, pi)
    coherence: np.ndarray  # shape: (n_pairs, height, width), values in [0, 1]
    pre_unwrap_mask: np.ndarray  # boolean mask (height, width) or (n_pairs, height, width)
    multilook_looks: tuple[int, int] = (1, 1)

    @property
    def valid_fraction(self) -> float:
        """Fraction of pixel observations retained by pre_unwrap_mask."""
        if self.pre_unwrap_mask.size == 0:
            return 0.0
        return float(np.mean(self.pre_unwrap_mask))


def wrap_phase(phase_rad: np.ndarray) -> np.ndarray:
    """Wrap continuous phase values into [-pi, pi) radians."""
    arr = np.asarray(phase_rad, dtype=np.float64)
    return np.angle(np.exp(1j * arr)).astype(np.float32)


def multilook_complex(array: np.ndarray, range_looks: int, azimuth_looks: int) -> np.ndarray:
    """Boxcar-average complex or real 2D/3D SLC/interferogram rasters by integer looks."""
    if range_looks < 1 or azimuth_looks < 1:
        raise InterferogramError(
            f"Multilook factors must be >= 1; got range={range_looks}, azimuth={azimuth_looks}."
        )
    arr = np.asarray(array)
    if arr.ndim not in (2, 3):
        raise InterferogramError(f"Expected 2D or 3D raster for multilooking; got ndim={arr.ndim}.")
    if range_looks == 1 and azimuth_looks == 1:
        return arr

    h, w = arr.shape[-2], arr.shape[-1]
    h_trim = (h // azimuth_looks) * azimuth_looks
    w_trim = (w // range_looks) * range_looks
    if h_trim == 0 or w_trim == 0:
        raise InterferogramError(
            f"Raster shape ({h}, {w}) is smaller than multilook window ({azimuth_looks}, {range_looks})."
        )

    cropped = arr[..., :h_trim, :w_trim]
    new_h = h_trim // azimuth_looks
    new_w = w_trim // range_looks
    if arr.ndim == 2:
        reshaped = cropped.reshape(new_h, azimuth_looks, new_w, range_looks)
        return np.nanmean(reshaped, axis=(1, 3))
    reshaped = cropped.reshape(arr.shape[0], new_h, azimuth_looks, new_w, range_looks)
    return np.nanmean(reshaped, axis=(2, 4))


def _box_sum(arr: np.ndarray, win_y: int, win_x: int) -> np.ndarray:
    """Compute centered window sum via uniform convolution over the last two axes."""
    from scipy.ndimage import uniform_filter

    scale = float(win_y * win_x)
    if np.iscomplexobj(arr):
        real_mean = uniform_filter(arr.real.astype(np.float64), size=(win_y, win_x), mode="nearest")
        imag_mean = uniform_filter(arr.imag.astype(np.float64), size=(win_y, win_x), mode="nearest")
        return (real_mean + 1j * imag_mean) * scale
    return uniform_filter(arr.astype(np.float64), size=(win_y, win_x), mode="nearest") * scale


def compute_complex_coherence(
    primary_slc: np.ndarray,
    secondary_slc: np.ndarray,
    window_size: tuple[int, int] = (5, 5),
) -> tuple[np.ndarray, np.ndarray]:
    """Compute wrapped differential interferogram (rad) and spatial coherence gamma in [0, 1]."""
    win_y, win_x = window_size
    if win_y < 1 or win_x < 1:
        raise InterferogramError(f"Coherence window dimensions must be >= 1; got {window_size}.")

    s1 = np.asarray(primary_slc, dtype=np.complex128)
    s2 = np.asarray(secondary_slc, dtype=np.complex128)
    if s1.shape != s2.shape or s1.ndim != 2:
        raise InterferogramError(
            f"SLC inputs must share identical 2D shape; got {s1.shape} and {s2.shape}."
        )

    cross = np.conj(s1) * s2
    num = _box_sum(cross, win_y, win_x)
    p1 = _box_sum(np.abs(s1) ** 2, win_y, win_x)
    p2 = _box_sum(np.abs(s2) ** 2, win_y, win_x)

    denom = np.sqrt(np.maximum(p1 * p2, 0.0))
    coherence = np.zeros_like(denom, dtype=np.float32)
    valid = denom > 1e-12
    coherence[valid] = np.clip(np.abs(num[valid]) / denom[valid], 0.0, 1.0).astype(np.float32)

    wrapped = np.angle(num).astype(np.float32)
    return wrapped, coherence


def apply_pre_unwrap_coherence_mask(
    coherence: np.ndarray,
    min_coherence: float,
    water_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Build pixel reliability mask prior to unwrapping and reject empty masks loudly."""
    if not (0.0 <= min_coherence <= 1.0):
        raise InterferogramError(
            f"pre_unwrap_coherence_min must lie in [0, 1]; got {min_coherence}."
        )

    coh = np.asarray(coherence, dtype=np.float32)
    finite = np.isfinite(coh)
    mask = finite & (coh >= min_coherence)

    if water_mask is not None:
        wmask = np.asarray(water_mask, dtype=bool)
        mask = mask & (~wmask)

    if int(np.count_nonzero(mask)) == 0:
        raise InterferogramError(
            f"Pre-unwrap masking with threshold {min_coherence:.3f} left 0 valid pixels."
        )
    return mask


def generate_interferograms_from_slc_cube(
    slc_cube: np.ndarray,
    network: PairNetwork,
    multilook_looks: tuple[int, int] = (1, 1),
    coherence_window: tuple[int, int] = (5, 5),
    pre_unwrap_coherence_min: float = 0.0,
    water_mask: np.ndarray | None = None,
) -> InterferogramStack:
    """Form wrapped interferograms and coherence directly from a co-registered complex SLC cube.

    Intended for pure-CPU synthetic verification and lightweight local stacks.
    Never treats wrapped phase as calibrated LOS deformation velocity.
    """
    cube = np.asarray(slc_cube)
    if cube.ndim != 3:
        raise InterferogramError(f"Expected 3D SLC cube (n_epochs, h, w); got shape {cube.shape}.")
    if cube.shape[0] != len(network.epochs):
        raise InterferogramError(
            f"SLC epoch count {cube.shape[0]} does not match PairNetwork epochs {len(network.epochs)}."
        )

    rng_looks, az_looks = multilook_looks
    h_raw, w_raw = cube.shape[1], cube.shape[2]
    h_out = h_raw // az_looks
    w_out = w_raw // rng_looks
    if h_out == 0 or w_out == 0:
        raise InterferogramError("Multilook looks exceed SLC spatial dimensions.")

    n_pairs = len(network.edges)
    wrapped_stack = np.empty((n_pairs, h_out, w_out), dtype=np.float32)
    coherence_stack = np.empty((n_pairs, h_out, w_out), dtype=np.float32)

    for idx, edge in enumerate(network.edges):
        s1 = cube[edge.primary_idx]
        s2 = cube[edge.secondary_idx]
        cross_full = np.conj(s1) * s2
        if rng_looks > 1 or az_looks > 1:
            cross_ml = multilook_complex(cross_full, range_looks=rng_looks, azimuth_looks=az_looks)
            p1_ml = multilook_complex(
                np.abs(s1) ** 2, range_looks=rng_looks, azimuth_looks=az_looks
            )
            p2_ml = multilook_complex(
                np.abs(s2) ** 2, range_looks=rng_looks, azimuth_looks=az_looks
            )
            cross_sum = _box_sum(cross_ml, coherence_window[0], coherence_window[1])
            p1_sum = _box_sum(p1_ml, coherence_window[0], coherence_window[1])
            p2_sum = _box_sum(p2_ml, coherence_window[0], coherence_window[1])
            denom = np.sqrt(np.maximum(p1_sum * p2_sum, 0.0))
            coh = np.zeros_like(denom, dtype=np.float32)
            valid = denom > 1e-12
            coh[valid] = np.clip(np.abs(cross_sum[valid]) / denom[valid], 0.0, 1.0).astype(
                np.float32
            )
            wrapped = np.angle(cross_sum).astype(np.float32)
        else:
            wrapped, coh = compute_complex_coherence(s1, s2, window_size=coherence_window)

        wrapped_stack[idx] = wrapped
        coherence_stack[idx] = coh

    mask_water = None
    if water_mask is not None:
        if rng_looks > 1 or az_looks > 1:
            w_float = multilook_complex(
                water_mask.astype(np.float32), range_looks=rng_looks, azimuth_looks=az_looks
            )
            mask_water = w_float >= 0.5
        else:
            mask_water = np.asarray(water_mask, dtype=bool)

    pre_mask = apply_pre_unwrap_coherence_mask(
        coherence_stack,
        min_coherence=pre_unwrap_coherence_min,
        water_mask=mask_water,
    )

    return InterferogramStack(
        pair_ids=tuple(edge.pair_id for edge in network.edges),
        wrapped_phase_rad=wrapped_stack,
        coherence=coherence_stack,
        pre_unwrap_mask=pre_mask,
        multilook_looks=multilook_looks,
    )


def goldstein_filter_2d(
    wrapped_phase: np.ndarray,
    alpha: float = 0.5,
    patch_size: int = 16,
) -> np.ndarray:
    """Apply simplified block FFT adaptive Goldstein phase filtering on 2D wrapped phase.

    When `alpha == 0.0`, returns the input wrapped phase unchanged (recommended when
    testing steep urban subsidence gradients where smoothing risks dilution).
    """
    if not (0.0 <= alpha <= 1.0):
        raise InterferogramError(f"Goldstein alpha must lie in [0, 1]; got {alpha}.")
    if patch_size < 4:
        raise InterferogramError(f"patch_size must be >= 4; got {patch_size}.")

    phi = np.asarray(wrapped_phase, dtype=np.float64)
    if phi.ndim != 2:
        raise InterferogramError(f"Expected 2D wrapped phase array; got shape {phi.shape}.")
    if alpha == 0.0:
        return phi.astype(np.float32)

    valid = np.isfinite(phi)
    cpx = np.where(valid, np.exp(1j * phi), 0.0 + 0.0j)
    rows, cols = cpx.shape
    step = max(2, patch_size // 2)
    accum = np.zeros_like(cpx)
    weights = np.zeros((rows, cols), dtype=np.float64)

    win_y = min(patch_size, rows)
    win_x = min(patch_size, cols)
    # Trim endpoints of Hanning (N+2) so edge pixels keep strictly positive weights.
    wy = np.hanning(win_y + 2)[1:-1]
    wx = np.hanning(win_x + 2)[1:-1]
    taper = np.outer(wy, wx)

    r_starts = list(range(0, max(1, rows - win_y + 1), step))
    if r_starts[-1] != max(0, rows - win_y):
        r_starts.append(max(0, rows - win_y))
    c_starts = list(range(0, max(1, cols - win_x + 1), step))
    if c_starts[-1] != max(0, cols - win_x):
        c_starts.append(max(0, cols - win_x))

    for r0 in r_starts:
        for c0 in c_starts:
            patch = cpx[r0 : r0 + win_y, c0 : c0 + win_x]
            spec = np.fft.fft2(patch)
            mag = np.abs(spec)
            max_mag = float(np.max(mag))
            if max_mag > 1e-12:
                weight = (mag / max_mag) ** alpha
                filtered_patch = np.fft.ifft2(spec * weight)
            else:
                filtered_patch = patch
            accum[r0 : r0 + win_y, c0 : c0 + win_x] += filtered_patch * taper
            weights[r0 : r0 + win_y, c0 : c0 + win_x] += taper

    out = np.full((rows, cols), np.nan, dtype=np.float32)
    ok = valid & (weights > 1e-12)
    out[ok] = np.angle(accum[ok] / weights[ok]).astype(np.float32)
    return out


@dataclass(frozen=True)
class DiskPairSpec:
    """File-level contract for one on-disk topsStack interferogram & unwrap pair."""

    pair_id: str
    primary_date: str
    secondary_date: str
    primary_slc: Path
    secondary_slc: Path
    pair_dir: Path
    int_path: Path
    cor_path: Path
    unw_path: Path
    conncomp_path: Path


def validate_tops_stack_coreg_dir(coreg_dir: Path, network: PairNetwork) -> dict[str, Path]:
    """Validate WS-A MOD-04 topsStack radar-geometry directory before pair processing."""
    root = Path(coreg_dir)
    merged = root / "merged"
    geom_dir = merged / "geom_reference"
    slc_dir = merged / "SLC"

    if not geom_dir.is_dir():
        raise InterferogramError(f"Missing topsStack geom_reference directory: {geom_dir}")
    for name in ("lat", "lon", "hgt", "los"):
        rdr = geom_dir / f"{name}.rdr.full"
        xml = geom_dir / f"{name}.rdr.full.xml"
        if not rdr.is_file() or rdr.stat().st_size == 0:
            raise InterferogramError(f"Missing or empty radar geometry file: {rdr}")
        if not xml.is_file() or xml.stat().st_size == 0:
            raise InterferogramError(f"Missing or empty radar geometry XML: {xml}")

    if not slc_dir.is_dir():
        raise InterferogramError(f"Missing topsStack SLC directory: {slc_dir}")
    for ep in network.epochs:
        stamp = ep.acquisition_date.strftime("%Y%m%d")
        slc = slc_dir / stamp / f"{stamp}.slc.full"
        xml = slc_dir / stamp / f"{stamp}.slc.full.xml"
        if not slc.is_file() or slc.stat().st_size == 0:
            raise InterferogramError(f"Missing or empty co-registered SLC for {stamp}: {slc}")
        if not xml.is_file() or xml.stat().st_size == 0:
            raise InterferogramError(f"Missing or empty SLC XML for {stamp}: {xml}")

    return {
        "coreg_dir": root,
        "merged_dir": merged,
        "geom_reference_dir": geom_dir,
        "slc_dir": slc_dir,
    }


def prepare_disk_pair_specs(
    coreg_dir: Path,
    work_dir: Path,
    network: PairNetwork,
) -> tuple[DiskPairSpec, ...]:
    """Build deterministic pair paths inside `work_dir/interferograms/<pair_id>`."""
    validated = validate_tops_stack_coreg_dir(coreg_dir, network)
    slc_dir = validated["slc_dir"]
    specs: list[DiskPairSpec] = []
    for edge in network.edges:
        p1 = edge.primary_date.strftime("%Y%m%d")
        p2 = edge.secondary_date.strftime("%Y%m%d")
        pair_dir = Path(work_dir) / "interferograms" / edge.pair_id
        specs.append(
            DiskPairSpec(
                pair_id=edge.pair_id,
                primary_date=p1,
                secondary_date=p2,
                primary_slc=slc_dir / p1 / f"{p1}.slc.full",
                secondary_slc=slc_dir / p2 / f"{p2}.slc.full",
                pair_dir=pair_dir,
                int_path=pair_dir / "filt_fine.int",
                cor_path=pair_dir / "filt_fine.cor",
                unw_path=pair_dir / "filt_fine.unw",
                conncomp_path=pair_dir / "filt_fine.unw.conncomp",
            )
        )
    return tuple(specs)


def resolve_tops_stack_script(script_name: str) -> Path | None:
    """Resolve an ISCE2 topsStack script on PATH or under `<sys.prefix>/share/isce2/topsStack`."""
    on_path = shutil.which(script_name)
    if on_path is not None:
        return Path(on_path)
    candidate = Path(sys.prefix) / "share" / "isce2" / "topsStack" / script_name
    if candidate.is_file():
        return candidate
    return None


def build_tops_stack_pair_commands(
    spec: DiskPairSpec,
    *,
    multilook_looks: tuple[int, int] = (20, 4),
    goldstein_alpha: float = 0.5,
    python_executable: str | None = None,
) -> tuple[list[str], list[str]]:
    """Build real conda-forge ISCE2 topsStack `generateIgram.py` and `FilterAndCoherence.py` commands."""
    py_exe = python_executable or sys.executable
    gen_script = resolve_tops_stack_script("generateIgram.py")
    filt_script = resolve_tops_stack_script("FilterAndCoherence.py")
    if gen_script is None or filt_script is None:
        raise InterferogramError(
            "Missing ISCE2 topsStack scripts (generateIgram.py / FilterAndCoherence.py) on PATH or in share/isce2/topsStack."
        )
    raw_int = spec.pair_dir / "fine.int"
    gen_cmd = [
        py_exe,
        str(gen_script),
        "-m",
        str(spec.primary_slc.parent),
        "-s",
        str(spec.secondary_slc.parent),
        "-i",
        str(raw_int),
        "-f",
    ]
    filt_cmd = [
        py_exe,
        str(filt_script),
        "-i",
        str(raw_int),
        "-f",
        str(spec.int_path),
        "-c",
        str(spec.cor_path),
        "-s",
        f"{goldstein_alpha:.3f}",
        "-r",
        str(multilook_looks[0]),
        "-z",
        str(multilook_looks[1]),
    ]
    return gen_cmd, filt_cmd


def build_isce2_ifg_command(
    coreg_stack_dir: Path,
    work_dir: Path,
    network: PairNetwork,
    multilook_looks: tuple[int, int] = (20, 4),
) -> list[str]:
    """Construct reproducible ISCE2 topsStack interferogram stage command arguments."""
    rng_looks, az_looks = multilook_looks
    return [
        "run_files_isce2",
        "--stack-dir",
        str(coreg_stack_dir),
        "--work-dir",
        str(work_dir),
        "--num-pairs",
        str(len(network.edges)),
        "--range-looks",
        str(rng_looks),
        "--azimuth-looks",
        str(az_looks),
    ]


def isce_conjugate_cross_product(
    primary_slc: np.ndarray,
    secondary_slc: np.ndarray,
) -> np.ndarray:
    """Multiply ISCE2 SLCs as ``primary * conj(secondary)`` for MintPy compatibility.

    Matches ISCE2 `topsStack/generateIgram.py` (`reference * np.conj(secondary)`),
    where ground subsidence away from the sensor produces positive wrapped/unwrapped
    interferometric phase that MintPy (`-wavelength / (4 * pi)`) converts to negative
    Line-of-Sight displacement.
    """
    return np.asarray(primary_slc) * np.conj(secondary_slc)


def generate_merged_slc_pair_rasters(
    spec: DiskPairSpec,
    *,
    multilook_looks: tuple[int, int] = (20, 4),
    goldstein_alpha: float = 0.5,
    coherence_window: tuple[int, int] = (5, 5),
) -> tuple[Path, Path]:
    """Form multilooked interferogram and coherence rasters from merged ISCE2 `.slc.full(.vrt)` files.

    `ISCE2 topsStack`'s `generateIgram.py` requires burst-level `IW*` subdirectories, whereas
    `stackSentinel.py -W slc` produces merged `merged/SLC/YYYYMMDD/YYYYMMDD.slc.full(.vrt)`
    rasters. This helper streams/reads those merged GDAL-compatible SLCs in line blocks to keep
    laptop RAM bounded, computes multilooked interferometric phase and coherence, optionally applies
    Goldstein filtering, and writes GeoTIFF `int_path` (`complex64`) and `cor_path` (`float32`).
    """
    try:
        import rasterio  # type: ignore
        from rasterio.transform import Affine  # type: ignore
        from rasterio.windows import Window  # type: ignore
    except ImportError as exc:
        raise InterferogramError(
            "Merged-SLC pair formation requires `rasterio` in the active environment."
        ) from exc

    rng_looks, az_looks = int(multilook_looks[0]), int(multilook_looks[1])
    if rng_looks < 1 or az_looks < 1:
        raise InterferogramError(
            f"multilook_looks must be positive integers; got {multilook_looks}."
        )

    def _open_slc_path(slc_path: Path) -> Path:
        vrt = Path(f"{slc_path}.vrt")
        if vrt.is_file():
            return vrt
        if slc_path.is_file():
            return slc_path
        raise InterferogramError(f"Missing merged SLC raster: {slc_path}")

    p_src_path = _open_slc_path(spec.primary_slc)
    s_src_path = _open_slc_path(spec.secondary_slc)
    spec.pair_dir.mkdir(parents=True, exist_ok=True)

    with rasterio.open(p_src_path) as src_p, rasterio.open(s_src_path) as src_s:
        if (src_p.height, src_p.width) != (src_s.height, src_s.width):
            raise InterferogramError(
                f"Merged SLC shape mismatch: {(src_p.height, src_p.width)} vs {(src_s.height, src_s.width)}."
            )
        height, width = int(src_p.height), int(src_p.width)
        out_rows = height // az_looks
        out_cols = width // rng_looks
        if out_rows < 2 or out_cols < 2:
            raise InterferogramError(
                f"Multilook factor {multilook_looks} collapses {(height, width)} below 2x2."
            )

        # Stream strips aligned to azimuth looks so memory stays bounded on large merged SLCs.
        strip_out_rows = max(16, 256 // az_looks)
        used_width = out_cols * rng_looks
        igram_ml = np.empty((out_rows, out_cols), dtype=np.complex64)
        p1_ml = np.empty((out_rows, out_cols), dtype=np.float32)
        p2_ml = np.empty((out_rows, out_cols), dtype=np.float32)

        for out_r0 in range(0, out_rows, strip_out_rows):
            n_out = min(strip_out_rows, out_rows - out_r0)
            in_r0 = out_r0 * az_looks
            in_h = n_out * az_looks
            win = Window(0, in_r0, used_width, in_h)
            arr1 = src_p.read(1, window=win).astype(np.complex64, copy=False)
            arr2 = src_s.read(1, window=win).astype(np.complex64, copy=False)
            igram_ml[out_r0 : out_r0 + n_out] = multilook_complex(
                isce_conjugate_cross_product(arr1, arr2), rng_looks, az_looks
            )
            p1_ml[out_r0 : out_r0 + n_out] = multilook_complex(
                (arr1.real * arr1.real + arr1.imag * arr1.imag).astype(np.complex64),
                rng_looks,
                az_looks,
            ).real
            p2_ml[out_r0 : out_r0 + n_out] = multilook_complex(
                (arr2.real * arr2.real + arr2.imag * arr2.imag).astype(np.complex64),
                rng_looks,
                az_looks,
            ).real

        src_crs = src_p.crs
        src_transform = src_p.transform

    win_y, win_x = int(coherence_window[0]), int(coherence_window[1])
    num = _box_sum(igram_ml.astype(np.complex128), win_y, win_x)
    denom = np.sqrt(
        np.maximum(
            _box_sum(p1_ml.astype(np.float64), win_y, win_x)
            * _box_sum(p2_ml.astype(np.float64), win_y, win_x),
            0.0,
        )
    )
    coh = np.zeros_like(denom, dtype=np.float32)
    valid_coh = denom > 1e-12
    coh[valid_coh] = np.clip(np.abs(num[valid_coh]) / denom[valid_coh], 0.0, 1.0).astype(np.float32)
    phase = np.angle(igram_ml).astype(np.float32)
    if goldstein_alpha > 0.0:
        phase = goldstein_filter_2d(phase, alpha=goldstein_alpha)
    amp = np.abs(igram_ml).astype(np.float32)
    out_igram = np.where(np.isfinite(phase), amp * np.exp(1j * phase), 0.0 + 0.0j).astype(
        np.complex64
    )

    out_transform = (
        src_transform * Affine.scale(rng_looks, az_looks) if src_transform is not None else None
    )
    meta = {
        "driver": "GTiff",
        "height": out_rows,
        "width": out_cols,
        "count": 1,
        "crs": src_crs,
        "transform": out_transform,
    }
    with rasterio.open(spec.int_path, "w", dtype="complex64", **meta) as dst:
        dst.write(out_igram, 1)
    with rasterio.open(spec.cor_path, "w", dtype="float32", nodata=np.nan, **meta) as dst:
        dst.write(coh, 1)
    return spec.int_path, spec.cor_path
