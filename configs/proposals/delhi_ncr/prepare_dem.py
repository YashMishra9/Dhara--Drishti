"""Build the proposed Delhi ellipsoidal DEM from the pinned raster sources."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import isce  # noqa: F401  # Registers the installed ISCE2 packages.
import isceobj
import numpy as np
from osgeo import gdal

BOUNDS = (76.53, 28.22, 77.64, 28.84)
DEGREE_PER_PIXEL = 1 / 3600


def verify_sources(directory: Path, source_manifest: Path) -> list[Path]:
    records = json.loads(source_manifest.read_text(encoding="utf-8"))["dem_sources"]
    paths = []
    for record in records:
        path = directory / record["filename"]
        if not record.get("sha256"):
            raise ValueError(f"Source download and checksum are pending: {path.name}")
        digest = sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != record["sha256"]:
            raise ValueError(f"SHA-256 mismatch: {path}")
        paths.append(path)
    return paths


def align_raster(input_raster):
    return gdal.Warp(
        "",
        input_raster,
        format="MEM",
        outputBounds=BOUNDS,
        dstSRS="EPSG:4326",
        xRes=DEGREE_PER_PIXEL,
        yRes=DEGREE_PER_PIXEL,
        resampleAlg="bilinear",
        outputType=gdal.GDT_Float32,
        dstNodata=float("nan"),
    )


def build_dem(sources: list[Path], destination: Path) -> None:
    # Treat source rasters as horizontal WGS84 grids and explicitly apply h = H + N.
    orthometric_tiles = [
        gdal.Translate("", str(path), format="MEM", outputSRS="EPSG:4326") for path in sources[:2]
    ]
    mosaic = gdal.BuildVRT("", orthometric_tiles)
    heights = align_raster(mosaic)
    geoid_input = gdal.Translate("", str(sources[2]), format="MEM", outputSRS="EPSG:4326")
    undulation = align_raster(geoid_input)
    orthometric = heights.ReadAsArray()
    shift = undulation.ReadAsArray()
    if not np.isfinite(orthometric).all() or not np.isfinite(shift).all():
        raise ValueError("Incomplete DEM or geoid coverage in the padded burst footprint")
    ellipsoidal = orthometric + shift
    ellipsoidal.astype("<f4").tofile(destination)

    img = isceobj.createDemImage()
    img.setFilename(str(destination))
    img.setWidth(heights.RasterXSize)
    img.setLength(heights.RasterYSize)
    img.setAccessMode("READ")
    img.dataType = "FLOAT"
    img.reference = "WGS84"
    x0, dx, _, y0, _, dy = heights.GetGeoTransform()
    img.firstLongitude = x0
    img.firstLatitude = y0
    img.deltaLongitude = dx
    img.deltaLatitude = dy
    img.renderHdr()

    reader = isceobj.createDemImage()
    reader.load(str(destination) + ".xml")
    vrt = gdal.Open(str(destination) + ".vrt")
    if reader.reference != "WGS84" or not np.array_equal(vrt.ReadAsArray(), ellipsoidal):
        raise ValueError("ISCE DEM sidecar validation failed")
    print(
        f"Validated {heights.RasterXSize} x {heights.RasterYSize} WGS84 DEM, "
        f"geoid shift {shift.min():.2f} to {shift.max():.2f} m"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    gdal.UseExceptions()
    sources = verify_sources(args.source_directory, Path(__file__).with_name("sources.json"))
    build_dem(sources, args.destination)


if __name__ == "__main__":
    main()
