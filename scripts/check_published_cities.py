"""Check live-city viewer exports against local release files and isolated FastAPI.

Run after prepare-native and published-cities.spec.mjs. No network or pipeline work.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from fastapi.testclient import TestClient
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom

from dhara_drishti.api.app import create_app

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend"
DATA = WEB / "src/data/verified"


def read(path):
    return json.loads(path.read_bytes())


def check_city(client, root, city, entry):
    meta = entry["meta"]
    folder = root / city
    cache = WEB / ".prod03"
    if "dataset" in entry:
        cache = cache / city / entry["dataset"]
    hashes = {}
    for line in (folder / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split()
        assert name == Path(name).name
        asset = folder / name if name in {"release.json", "map_manifest.json"} else cache / name
        assert hashlib.sha256(asset.read_bytes()).hexdigest() == digest, name
        hashes[name] = digest
    manifest = read(folder / "map_manifest.json")
    for key in [
        "city_id",
        "run_id",
        "reference_latlon",
        "epoch_count",
        "epoch_start",
        "epoch_end",
        "units",
    ]:
        assert manifest[key] == meta[key], key
    if "dataset" in entry:
        assert hashes["map_manifest.json"] == entry["manifest_sha256"]
        assert manifest["config_hash"] == entry["config_hash"]
        release = read(folder / "release.json")
        for key in ["dates", "dataset", "direction", "track", "pair_count", "supplements"]:
            assert release[key] == entry[key]
    for asset in meta["release_assets"] + entry.get("supplements", []):
        assert asset["sha256"] == hashes[asset["filename"]]
    api = client.get("/api/v1/deformation", params={"city_id": city}).json()
    assert api["run_id"] == meta["run_id"] and api["native_tiles_ready"]
    ts = client.get("/api/v1/timeseries", params={"city_id": city}).json()
    assert len(ts["dates"]) == meta["epoch_count"]
    if "dates" in entry:
        assert ts["dates"] == entry["dates"]
        assert "No independent WS-C review" in api["validation_note"]
        assert client.get("/api/v1/hotspots", params={"city_id": city}).status_code == 422
    bands = {}
    for asset in meta["release_assets"]:
        with rasterio.open(cache / asset["filename"]) as src:
            assert src.crs.to_epsg() == manifest["crs_epsg"] == meta["source_crs_epsg"]
            assert list(src.shape) == meta["source_shape"]
            assert list(src.transform)[:6] == manifest["transform"]
            assert src.transform.a > 0 > src.transform.e
            bands[Path(asset["filename"]).stem] = src.read(1)
            affine, crs = src.transform, src.crs
    valid = bands["quality_mask"] == 1
    assert valid.sum() == meta["summary_stats"]["valid_pixel_count"]
    for width in (1440, 390):
        data = read(root / "shots" / f"{city}-{width}.json")
        for browser in [
            data["point"]["rows"][0],
            dict(data["region"]["properties"], geometry=data["region"]["geometry"]),
        ]:
            geom = browser["geometry"]
            body = {"city_id": city, "geometry": geom}
            result = client.post("/api/v1/area-analysis", json=body).json()
            report = client.post("/api/v1/reports", json={**body, "format": "json"}).json()
            assert report["summary"] == result and result["dataset"] == api["dataset"]
            if geom["type"] == "Point":
                assert (
                    report["timeseries"]["series_mean_mm"]
                    == data["point"]["history"]["series_mean_mm"]
                )
                for other in ("delhi_ncr", "ahmedabad", "kolkata"):
                    if other != city:
                        outside = client.post(
                            "/api/v1/area-analysis", json={**body, "city_id": other}
                        ).json()
                        assert outside["velocity"] is None and outside["valid"] == 0
            selected = geometry_mask(
                [transform_geom("EPSG:4326", crs, geom)], valid.shape, affine, invert=True
            )
            assert selected.sum() == result["total"] == browser["total"]
            keep = selected & valid
            assert keep.sum() == result["valid"] == browser["valid"]
            for key in ["coverage", "uncertainty", "coherence"]:
                np.testing.assert_allclose(result[key], browser[key], atol=1e-9)
            for key, val in result["velocity"].items():
                np.testing.assert_allclose(val, browser["velocity"][key], atol=1e-9)
            values = bands["velocity_los_mmyr"][keep].astype(float)
            for key, stat in [("mean", np.mean), ("median", np.median), ("sd", np.std)]:
                np.testing.assert_allclose(result["velocity"][key], stat(values), atol=1e-9)
            for key, band in [
                ("coherence", "temporal_coherence"),
                ("uncertainty", "velocity_std_mmyr"),
            ]:
                np.testing.assert_allclose(
                    result[key], np.median(bands[band][keep].astype(float)), atol=1e-9
                )
        print(
            city,
            width,
            len(hashes),
            result["valid"],
            result["total"],
            result["velocity"]["mean"],
            result["velocity"]["median"],
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O for acceptance checks")
    with TestClient(create_app()) as client:
        for city, entry in {
            "delhi_ncr": {"meta": read(DATA / "delhi_b0_raster_meta.json")},
            **read(DATA / "city_releases.json"),
        }.items():
            check_city(client, Path(sys.argv[1]), city, entry)
