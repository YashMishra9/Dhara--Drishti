"""Post-resampling amplitude registration diagnostics on merged radar SLCs."""

from pathlib import Path

import numpy as np
from scipy.signal import correlate

GRID_STEP = 128
CHIP_SIZE = 128
SEARCH_RADIUS = 4
MIN_CORRELATION = 0.35


def measure(reference, secondary, radius):
    reference = reference - reference.mean()
    scores = correlate(secondary, reference, mode="valid")
    for y, x in np.ndindex(scores.shape):
        window = secondary[y : y + reference.shape[0], x : x + reference.shape[1]]
        scores[y, x] /= max(
            np.linalg.norm(reference) * np.linalg.norm(window - window.mean()), 1e-12
        )
    y, x = np.unravel_index(scores.argmax(), scores.shape)
    peak = scores[y, x]
    if peak < MIN_CORRELATION or not (0 < y < 2 * radius and 0 < x < 2 * radius):
        return None

    azimuth = scores[y - 1, x], scores[y + 1, x]
    range_ = scores[y, x - 1], scores[y, x + 1]
    if any(left + right >= 2 * peak for left, right in (azimuth, range_)):
        return None

    def interpolate(left, right):
        return 0.5 * (left - right) / (left - 2 * peak + right)

    return (
        float(y - radius + interpolate(*azimuth)),
        float(x - radius + interpolate(*range_)),
        float(peak),
    )


def iter_offset_samples(reference, secondary, latitude, longitude, bounds):
    """Yield candidate chip centers and any valid secondary-minus-reference estimate."""
    width, height = reference.RasterXSize, reference.RasterYSize
    if any(
        (ds.RasterXSize, ds.RasterYSize) != (width, height)
        for ds in (secondary, latitude, longitude)
    ):
        raise ValueError("SLC and geometry raster shapes differ")
    west, south, east, north = bounds
    half = CHIP_SIZE // 2
    padding = half + SEARCH_RADIUS
    for row in range(GRID_STEP, height - padding, GRID_STEP):
        lats, lons = [ds.ReadAsArray(0, row, width, 1)[0] for ds in (latitude, longitude)]
        for col in range(GRID_STEP, width - padding, GRID_STEP):
            if not (south <= lats[col] <= north and west <= lons[col] <= east):
                continue
            a = reference.ReadAsArray(col - half, row - half, CHIP_SIZE, CHIP_SIZE)
            b = secondary.ReadAsArray(col - padding, row - padding, 2 * padding, 2 * padding)
            estimate = None
            if all(np.all(np.isfinite(chip) & (chip != 0)) for chip in (a, b)):
                estimate = measure(np.log1p(np.abs(a)), np.log1p(np.abs(b)), SEARCH_RADIUS)
            yield (row, col, float(lats[col]), float(lons[col]), estimate)


def summarize_offsets(rows):
    accepted = [row[-1] for row in rows if row[-1] is not None]
    result = {
        "status": "MEASURED" if accepted else "INCONCLUSIVE",
        "candidate_windows": len(rows),
        "accepted_windows": len(accepted),
    }
    if accepted:
        values = np.array(accepted)
        for axis, offsets in zip(("azimuth", "range"), values[:, :2].T):
            result[axis] = {
                "median_px": float(np.median(offsets)),
                "p95_absolute_px": float(np.percentile(np.abs(offsets), 95)),
                "max_absolute_px": float(np.max(np.abs(offsets))),
            }
    return result


def measure_stack_offsets(merged: Path, dates: list[str], bounds: tuple[float, ...]) -> dict:
    """Measure every secondary against the reference without rerunning co-registration."""
    from osgeo import gdal

    def slc(stamp):
        return merged / "SLC" / stamp / f"{stamp}.slc.full.vrt"

    with gdal.ExceptionMgr():
        reference = gdal.Open(str(slc(dates[0])))
        geometry = {
            axis: gdal.Open(str(merged / "geom_reference" / f"{axis}.rdr.full.vrt"))
            for axis in ("lat", "lon", "hgt", "los")
        }
        shape = (reference.RasterXSize, reference.RasterYSize)
        if any((ds.RasterXSize, ds.RasterYSize) != shape for ds in geometry.values()):
            raise ValueError("SLC and geometry raster shapes differ")
        if any(ds.RasterCount != (2 if axis == "los" else 1) for axis, ds in geometry.items()):
            raise ValueError("Expected single-band lat/lon/height and two-band incidence/LOS")
        pairs = {}
        for stamp in dates[1:]:
            secondary = gdal.Open(str(slc(stamp)))
            pairs[stamp] = summarize_offsets(
                list(
                    iter_offset_samples(
                        reference, secondary, geometry["lat"], geometry["lon"], bounds
                    )
                )
            )
    return {
        "status": "MEASURED"
        if all(p["status"] == "MEASURED" for p in pairs.values())
        else "INCONCLUSIVE",
        "method": "Normalized log-amplitude cross-correlation with parabolic peak interpolation",
        "reference_date": dates[0],
        "aoi_bounds_wsen": list(bounds),
        "grid_step_px": GRID_STEP,
        "chip_size_px": CHIP_SIZE,
        "search_radius_px": SEARCH_RADIUS,
        "min_chip_correlation": MIN_CORRELATION,
        "pairs": pairs,
    }
