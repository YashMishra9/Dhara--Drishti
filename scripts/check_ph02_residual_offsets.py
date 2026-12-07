"""Measure residual radar-pixel offsets from an existing two-epoch topsStack smoke."""

import argparse
import csv
from pathlib import Path

import numpy as np
from osgeo import gdal
from scipy.ndimage import shift
from scipy.signal import correlate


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
    if peak < 0.35 or not (0 < y < 2 * radius and 0 < x < 2 * radius):
        return None

    def interpolate(left, right):
        return 0.5 * (left - right) / (left - 2 * peak + right)

    return (
        y - radius + interpolate(scores[y - 1, x], scores[y + 1, x]),
        x - radius + interpolate(scores[y, x - 1], scores[y, x + 1]),
        peak,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("merged", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    gdal.UseExceptions()
    rng = np.random.default_rng(27)
    synthetic = rng.normal(size=(136, 136))
    displaced = shift(synthetic, (0.25, -0.35), order=3)
    estimate = measure(synthetic[4:-4, 4:-4], displaced, 4)
    np.testing.assert_allclose(estimate[:2], (0.25, -0.35), atol=0.2)

    files = sorted(args.merged.glob("SLC/*/*.slc.full.vrt"))
    ref, sec = [gdal.Open(str(path)) for path in files]
    lat, lon = [
        gdal.Open(str(args.merged / "geom_reference" / f"{axis}.rdr.full.vrt"))
        for axis in ("lat", "lon")
    ]
    width, height = ref.RasterXSize, ref.RasterYSize
    if any((ds.RasterXSize, ds.RasterYSize) != (width, height) for ds in (sec, lat, lon)):
        raise ValueError("SLC and geometry raster shapes differ")
    rows = []
    for y in range(128, height - 68, 128):
        lats, lons = [ds.ReadAsArray(0, y, width, 1)[0] for ds in (lat, lon)]
        for x in range(128, width - 68, 128):
            if not (28.48 <= lats[x] <= 28.62 and 77.00 <= lons[x] <= 77.13):
                continue
            a = ref.ReadAsArray(x - 64, y - 64, 128, 128)
            b = sec.ReadAsArray(x - 68, y - 68, 136, 136)
            result = None
            if all(np.all(np.isfinite(v) & (v != 0)) for v in (a, b)):
                result = measure(np.log1p(np.abs(a)), np.log1p(np.abs(b)), 4)
            rows.append((y, x, lats[x], lons[x], *(result or ("", "", ""))))
    if not any(row[-1] != "" for row in rows):
        raise ValueError("No valid residual offset estimates")
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            ("row", "column", "latitude", "longitude", "azimuth_px", "range_px", "correlation")
        )
        writer.writerows(rows)


if __name__ == "__main__":
    main()
