"""Synthetic tests of pinned GLO-30 planning and ISCE output."""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from dhara_drishti.acquisition.dem import (
    GEOID,
    dem_window,
    discover_glo30_tiles,
    prepare_glo30_dem,
)
from dhara_drishti.acquisition.manifest import sha256_file
from dhara_drishti.config import CityConfig

POSTING = 1 / 3600


def test_dem_tile_discovery_for_delhi_and_hemisphere_edges():
    bounds = dem_window((77, 28.48, 77.13, 28.62), (76.53, 28.22, 77.64, 28.84))
    assert discover_glo30_tiles(bounds) == (
        "Copernicus_DSM_COG_10_N28_00_E076_00_DEM.tif",
        "Copernicus_DSM_COG_10_N28_00_E077_00_DEM.tif",
    )
    assert discover_glo30_tiles(dem_window((-0.25, -0.25, 0.25, 0.25))) == tuple(
        f"Copernicus_DSM_COG_10_{lat}_00_{lon}_00_DEM.tif"
        for lat in ("S01", "N00")
        for lon in ("W001", "E000")
    )
    exact_edge = discover_glo30_tiles(dem_window((76.99, 28, 77, 28.01)))
    assert len(exact_edge) == 4
    with pytest.raises(ValueError, match="entire city AOI"):
        dem_window((77, 28, 78, 29), (77.01, 28, 78, 29))
    request = (76.9998, 28.0002, 77.0002, 28.0006)
    west, south, east, north = dem_window(request)
    assert west <= request[0] and south <= request[1]
    assert east >= request[2] and north >= request[3]


@pytest.fixture
def city():
    return CityConfig(
        "synthetic",
        (77 - 2 * POSTING, 28.01, 77 + 2 * POSTING, 28.011),
        32643,
        1,
        "ascending",
        date(2021, 1, 1),
        date(2021, 2, 1),
    )


def test_missing_dem_pins_fail_before_any_fetch(tmp_path, city):
    manifest = tmp_path / "sources.json"
    manifest.write_text(json.dumps({"dem_sources": []}))
    with pytest.raises(ValueError, match="Missing checksum-pinned DEM sources"):
        prepare_glo30_dem(city, None, manifest, tmp_path, tmp_path / "bundle", fetch=True)


@pytest.mark.parametrize("problem", [None, "checksum", "coverage", "geoid_nodata"])
def test_prepare_pinned_dem_with_real_gdal_and_isce(tmp_path, city, monkeypatch, problem):
    pytest.importorskip("isce")
    from dhara_drishti.acquisition.dem import _expose_proj_gdal_env

    _expose_proj_gdal_env()
    from osgeo import gdal, osr

    def forbid_network(*args, **kwargs):
        pytest.fail("Offline preparation contacted the network")

    monkeypatch.setattr("dhara_drishti.acquisition.aux_data.urlopen", forbid_network)
    cache = tmp_path / "cache"
    cache.mkdir()
    window = dem_window(city.aoi_bounds)
    west, south, east, north = window
    width = round((east - west) / POSTING)
    height = round((north - south) / POSTING)
    tiles = discover_glo30_tiles(window)
    assert len(tiles) == 2

    def write_grid(name, x, columns, value):
        path = cache / name
        dataset = gdal.GetDriverByName("GTiff").Create(
            str(path), columns, height, 1, gdal.GDT_Float32
        )
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(4979 if name == GEOID else 4326)
        dataset.SetSpatialRef(srs)
        dataset.SetGeoTransform((x, POSTING, 0, north, 0, -POSTING))
        band = dataset.GetRasterBand(1)
        band.SetNoDataValue(-9999)
        band.Fill(value)
        band = dataset = None
        return {"filename": name, "url": "https://example.org/" + name, "sha256": sha256_file(path)}

    sources = [
        write_grid(tiles[0], west, 1 if problem == "coverage" else 2, 100),
        write_grid(tiles[1], west + 2 * POSTING, 2, 200),
        write_grid(GEOID, west, width, -9999 if problem == "geoid_nodata" else -30),
    ]
    manifest = tmp_path / "sources.json"
    manifest.write_text(json.dumps({"dem_sources": sources}))
    output = tmp_path / "bundle"
    if problem:
        if problem == "checksum":
            (cache / tiles[0]).write_bytes(b"changed")
        with pytest.raises(ValueError, match="SHA-256 mismatch|Incomplete DEM"):
            prepare_glo30_dem(city, None, manifest, cache, output)
        assert not output.exists()
        return

    path = prepare_glo30_dem(city, None, manifest, cache, output)
    provenance = json.loads(path.read_text())
    candidate = provenance["candidate"]
    assert candidate["bounds_wsen"] == list(window)
    assert provenance["source_manifest_sha256"] == sha256_file(manifest)
    assert provenance["inputs"] == sources
    assert provenance["height_datum"] == "WGS84 ellipsoid"
    assert provenance["geoid_shift_m"] == [-30, -30]
    for record in (candidate["dem"], *candidate["dem_sidecars"]):
        assert record["sha256"] == sha256_file(output / record["path"])
    vrt_path = Path(str(output / candidate["dem"]["path"]) + ".vrt")
    vrt = gdal.Open(str(vrt_path))
    assert tuple(vrt.GetGeoTransform()) == (west, POSTING, 0, north, 0, -POSTING)
    np.testing.assert_array_equal(vrt.ReadAsArray(), np.tile([70, 70, 170, 170], (height, 1)))
    with pytest.raises(FileExistsError):
        prepare_glo30_dem(city, None, manifest, cache, output)


def test_expose_proj_gdal_env_sets_missing_dirs(monkeypatch, tmp_path):
    from dhara_drishti.acquisition import dem as dem_mod

    fake_prefix = tmp_path / "env"
    (fake_prefix / "share" / "proj").mkdir(parents=True)
    (fake_prefix / "share" / "gdal").mkdir(parents=True)
    (fake_prefix / "lib" / "gdalplugins").mkdir(parents=True)
    monkeypatch.setattr(dem_mod.sys, "prefix", str(fake_prefix))
    for key in ("PROJ_DATA", "PROJ_LIB", "GDAL_DATA", "GDAL_DRIVER_PATH"):
        monkeypatch.delenv(key, raising=False)

    dem_mod._expose_proj_gdal_env()
    assert dem_mod.os.environ["PROJ_DATA"] == str(fake_prefix / "share" / "proj")
    assert dem_mod.os.environ["PROJ_LIB"] == str(fake_prefix / "share" / "proj")
    assert dem_mod.os.environ["GDAL_DATA"] == str(fake_prefix / "share" / "gdal")
    assert dem_mod.os.environ["GDAL_DRIVER_PATH"] == str(fake_prefix / "lib" / "gdalplugins")
