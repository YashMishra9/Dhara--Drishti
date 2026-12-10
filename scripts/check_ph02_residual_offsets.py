"""Measure residual radar-pixel offsets from an existing two-epoch topsStack smoke."""

import argparse
import csv
from pathlib import Path

import numpy as np
from osgeo import gdal
from scipy.ndimage import shift

from dhara_drishti.preprocessing.residual_qc import iter_offset_samples, measure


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
    rows = [
        (row, col, latitude, longitude, *(result or ("", "", "")))
        for row, col, latitude, longitude, result in iter_offset_samples(
            ref, sec, lat, lon, (77.00, 28.48, 77.13, 28.62)
        )
    ]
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
