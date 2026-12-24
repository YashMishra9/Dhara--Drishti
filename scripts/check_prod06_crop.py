"""Offline integrity gate for the approved PROD-06 crop handoff. Never runs a job."""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from dhara_drishti.acquisition.manifest import sha256_file

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "docs/evidence/ph08/kolkata/kolkata_prod06_slc_crop_manifest.json"


def verified_epochs():
    receipt = json.loads(RECEIPT.read_bytes())
    registry = ROOT / "frontend/src/data/verified/city_releases.json"
    dates = json.loads(registry.read_bytes())["kolkata"]["dates"]
    epochs = receipt["epochs"]
    if (
        receipt["city_id"] != "kolkata"
        or receipt["window_srcwin"] != [100, 100, 128, 128]
        or receipt["total_bytes"] != sum(e["size_bytes"] for e in epochs)
        or receipt["total_bytes"] != 394218
        or [e["acquisition_date"] for e in epochs] != dates[:3]
        or len({e["sha256"] for e in epochs}) != 3
    ):
        raise ValueError("Crop receipt disagrees with the approved handoff")
    for e in epochs:
        stamp = e["acquisition_date"].replace("-", "")
        if (
            stamp != e["epoch_id"]
            or e["filename"] != f"{stamp}_slc_128x128.tif"
            or not math.isfinite(e["perp_baseline_m"])
        ):
            raise ValueError("Invalid crop epoch metadata")
    return epochs


def check_files(directory: Path, epochs: list[dict]) -> int:
    import rasterio

    support = np.ones((128, 128), dtype=bool)
    grid = None
    for e in epochs:
        path = directory / e["filename"]
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or linked crop: {path.name}")
        if path.stat().st_size != e["size_bytes"] or sha256_file(path) != e["sha256"]:
            raise ValueError(f"Crop integrity failure: {path.name}")
        with rasterio.open(path) as src:
            if src.driver != "GTiff" or src.shape != support.shape or src.dtypes != ("complex64",):
                raise ValueError("Expected a single complex64 128 x 128 TIFF")
            if grid is not None and grid != (src.transform, src.crs):
                raise ValueError("Inconsistent crop grids")
            grid = (src.transform, src.crs)
            pixels = src.read(1)
            support &= (src.read_masks(1) != 0) & np.isfinite(pixels) & (pixels != 0)
    if not support.any():
        raise ValueError("No finite nonzero common SLC support")
    return int(support.sum())


def verify_stack(base: Path, manifest: dict, epochs: list[dict]):
    """Compare the approved chips with the actual trusted runner inputs on disk."""
    import rasterio

    expected = [
        {k: row[k] for k in ("epoch_id", "acquisition_date", "perp_baseline_m")} for row in epochs
    ]
    if (
        manifest.get("coreg_dir") != "tops_stack"
        or manifest.get("city_id") != "kolkata"
        or manifest.get("mode") != "staged_coreg"
        or manifest.get("epochs") != expected
    ):
        raise ValueError("Registered stack does not match the approved crop")
    stack = base / "tops_stack"
    if stack.is_symlink() or any(p.is_symlink() for p in stack.rglob("*")):
        raise ValueError("Linked crop inputs are not allowed")
    for row in epochs:
        stamp = row["epoch_id"]
        full = stack / "merged" / "SLC" / stamp / f"{stamp}.slc.full"
        vrt = Path(f"{full}.vrt")
        with (
            rasterio.open(vrt if vrt.is_file() else full) as src,
            rasterio.open(base / "chips" / row["filename"]) as chip,
        ):
            if (
                src.shape != (128, 128)
                or src.dtypes != ("complex64",)
                or not np.array_equal(src.read(1), chip.read(1), equal_nan=True)
            ):
                raise ValueError(f"Registered SLC disagrees with chip {stamp}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        count = check_files(args.directory, verified_epochs())
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(
        f"Verified crop digests and {count} common samples. Radar geometry and runner checks still required."
    )
