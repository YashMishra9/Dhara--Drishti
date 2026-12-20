"""Synthetic 2x2 north-up UTM grids. No satellite observations."""

import hashlib
import json
import struct
from pathlib import Path

import pytest

from dhara_drishti.api.geometry import latlon_to_utm
from dhara_drishti.api.service import ApiDataError, DharaDataService

# Independent proj4 control points, also used in scripts/test-city-release.mjs.
CASES = [
    ("kolkata", 32645, 60, 22.55, 88.37, 640870.3184344451, 2494352.2488385267, -19),
    ("ahmedabad", 32643, 30, 23.05, 72.58, 252034.66852743237, 2551105.9270655853, 13),
]


def _store(path, value):
    raw = value if isinstance(value, bytes) else json.dumps(value).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def releases(tmp_path: Path):
    service = DharaDataService()
    service.native_dir = tmp_path
    service._entries = {}
    service._releases = {}
    for city, epsg, step, lat, lon, x, y, value in CASES:
        dataset = city + "-synthetic-test"
        folder = tmp_path / city / dataset
        folder.mkdir(parents=True)
        tile = b"".join(
            struct.pack("<Ifff", i, v, 1, 0.875) for i, v in [(0, value), (1, 0), (257, 2)]
        )
        digest = hashlib.sha256(tile).hexdigest()
        _store(folder / f"{digest}.bin", tile)
        dates = (
            ["2020-01-02", "2020-01-14", "2020-02-07"]
            if city == "kolkata"
            else ["2019-05-01", "2019-05-13"]
        )
        meta = dict(
            city_id=city,
            run_id="synthetic_" + city,
            source_crs_epsg=epsg,
            posting_m=step,
            units="mm/yr",
            geometry="test LOS",
            reference_latlon=[lat, lon],
            epoch_count=len(dates),
            source_shape=[2, 2],
            epoch_start=dates[0],
            epoch_end=dates[-1],
            wgs84_bounds=[lon - 0.01, lat - 0.01, lon + 0.01, lat + 0.01],
            sigma_stable_mmyr=1,
            validation_grade="TEST",
            validation_disclaimer="Synthetic only",
            release_assets=[],
            summary_stats={"valid_pixel_count": 3, "coverage_pct": 75},
        )
        grid = dict(
            epsg=epsg,
            width=2,
            height=2,
            x=x - step / 2,
            y=y + step / 2,
            step=step,
            valid=3,
            tiles={"0-0": digest},
            edge=256,
            hashes=[],
        )
        entry = dict(
            version=1,
            dataset=dataset,
            meta=meta,
            dates=dates,
            track=12 if city == "kolkata" else 34,
            direction="ascending" if city == "kolkata" else "descending",
            pair_count=len(dates) - 1,
            indexHash=_store(folder / "index.json", grid),
            supplements=[],
        )
        if city == "kolkata":
            block = dict(
                city_id=city,
                run_id=meta["run_id"],
                dates=dates,
                series_scale=0.1,
                radius_hint_m=90,
                cell_size_approx_m=120,
                cells=[[lon, lat, 3, 0, -5.67, -15, 1, -19, 2, 1, 0.875, "test", [0, None, -30]]],
            )
            entry["supplements"].append(
                {"filename": "grid.json", "sha256": _store(folder / "grid.json", block)}
            )
        service._entries[city] = entry
        service._releases[city] = service._release_view(city, entry)
    return service


@pytest.mark.parametrize("city,epsg,step,lat,lon,x,y,value", CASES)
def test_native_city_parity(releases, city, epsg, step, lat, lon, x, y, value):
    assert latlon_to_utm(lat, lon, epsg) == pytest.approx((x, y), abs=0.001)
    pt = {"type": "Point", "coordinates": [lon, lat]}
    result = releases.analyze_area(pt, city)
    assert result["velocity"]["mean"] == value
    assert result["uncertainty"] == 1 and result["coherence"] == 0.875
    assert releases.get_deformation(city)["source_crs_epsg"] == epsg
    other = "kolkata" if city == "ahmedabad" else "ahmedabad"
    assert releases.analyze_area(pt, other)["velocity"] is None
    assert releases.analyze_area(pt, city) == result
    _, report = releases.build_area_report(city_id=city, geometry_payload=pt)
    assert report["summary"] == result
    assert report["provenance"]["raster_crs"] == f"EPSG:{epsg}"
    assert not report["provenance"]["context"]
    for fmt in ("markdown", "html", "csv", "pdf"):
        _, body = releases.build_area_report(city_id=city, geometry_payload=pt, report_format=fmt)
        assert "delhi" not in str(body).lower() and "61-Epoch" not in str(body)
    # Include all four centres (one masked) and no exterior centres.
    d = step / 111195
    poly = {
        "type": "Polygon",
        "coordinates": [
            [
                [lon + a * d, lat + b * d]
                for a, b in [(-0.4, 0.4), (1.4, 0.4), (1.4, -1.4), (-0.4, -1.4), (-0.4, 0.4)]
            ]
        ],
    }
    region = releases.analyze_area(poly, city)
    assert (region["valid"], region["total"], region["coverage"]) == (3, 4, 75)
    assert region["velocity"]["mean"] == pytest.approx((value + 2) / 3)
    assert region["velocity"]["median"] == (2 if value > 0 else 0)
    assert (
        releases.analyze_area({"type": "Point", "coordinates": [lon + d, lat]}, city)["velocity"][
            "mean"
        ]
        == 0
    )
    assert (
        releases.analyze_area({"type": "Point", "coordinates": [lon, lat - d]}, city)["velocity"]
        is None
    )


def test_city_history_and_gaps(releases):
    assert releases.get_timeseries("kolkata", "block-0")["series_mean_mm"] == [0, None, -3]
    with pytest.raises(ApiDataError):
        releases.get_timeseries("ahmedabad")
    with pytest.raises(ApiDataError):
        releases.get_hotspots("kolkata")


def test_corrupt_release_rejected(releases):
    entry = releases._entries["kolkata"]
    with pytest.raises(ApiDataError):
        releases._release_view("ahmedabad", entry)
    with pytest.raises(ApiDataError):
        releases._release_view("kolkata", dict(entry, indexHash="0" * 64))


def test_http_city_switch_and_provenance(releases):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from dhara_drishti.api.app import create_app

    with TestClient(create_app(data_service=releases)) as client:
        for city, _, _, lat, lon, _, _, expected in CASES:
            query = {"city_id": city, "geometry": {"type": "Point", "coordinates": [lon, lat]}}
            response = client.post("/api/v1/area-analysis", json=query)
            assert response.status_code == 200
            measured = response.json()
            assert measured["velocity"]["mean"] == expected
            assert measured["dataset"] == city + "-synthetic-test"
            report = client.post("/api/v1/reports", json={**query, "format": "json"}).json()
            assert report["summary"] == measured
            assert report["provenance"]["run_id"] == "synthetic_" + city
            assert "Delhi" not in str(report)
            res = client.get("/api/v1/hotspots", params={"city_id": city})
            assert res.status_code == 422


def test_unbuilt_release_never_uses_pilot_tiles(monkeypatch, releases):
    read = DharaDataService._load_json
    # A registered tag with no generated assets (fresh checkout).
    entry = dict(releases._entries["kolkata"], dataset="kolkata-test-unbuilt")

    def load(path):
        if path.name == "city_releases.json":
            return {"kolkata": entry}
        return read(path)

    monkeypatch.setattr(DharaDataService, "_load_json", staticmethod(load))
    service = DharaDataService()
    assert service.get_city_summary("kolkata")["availability"] == "release_assets_unavailable"
    with pytest.raises(ApiDataError):
        service.analyze_area(
            {"type": "Point", "coordinates": [77.07316832, 28.52309929]}, "kolkata"
        )
    with pytest.raises(OSError):
        service.check_ready()
    with pytest.raises(OSError):
        service.verify_native()
