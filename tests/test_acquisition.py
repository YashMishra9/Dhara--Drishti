import io
import sys
from datetime import date
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from dhara_drishti.acquisition import aux_data
from dhara_drishti.acquisition.sentinel1 import query_sar_inventory
from dhara_drishti.config import CityConfig
from dhara_drishti.telemetry.profiler import CostLedger


def test_catalog_gaps_are_per_burst(monkeypatch):
    city = CityConfig(
        "synthetic", (76, 28, 78, 29), 32643, 1, "ascending", date(2020, 1, 1), date(2020, 3, 1)
    )
    features = []
    for burst, day in ((1, 1), (1, 1), (2, 13), (1, 25)):
        features.append(
            {
                "properties": {
                    "sceneName": f"S1_{burst}_IW1_202001{day:02}T000000_VV_FIXTURE-BURST",
                    "startTime": f"2020-01-{day:02}T00:00:00Z",
                }
            }
        )

    features.append(
        {
            "properties": {
                "sceneName": "outside-window",
                "startTime": "2020-03-02T00:00:00Z",
            }
        }
    )

    def fake_search(**query):
        assert query["processingLevel"] == ["BURST"]
        assert query["relativeOrbit"] == 1
        return SimpleNamespace(geojson=lambda: {"features": features})

    monkeypatch.setitem(
        sys.modules,
        "asf_search",
        SimpleNamespace(
            geo_search=fake_search,
            PLATFORM=SimpleNamespace(SENTINEL1="Sentinel-1"),
            PRODUCT_TYPE=SimpleNamespace(BURST="BURST"),
        ),
    )
    inventory = query_sar_inventory(city)
    assert [(gap.burst_id, gap.days) for gap in inventory.gaps] == [("1_IW1_VV", 24)]
    assert len(inventory.catalog["features"]) == 4
    assert inventory.observed_dates_by_burst["1_IW1_VV"] == (date(2020, 1, 1), date(2020, 1, 25))


class PublicResponse(io.BytesIO):
    def geturl(self):
        return "https://example.org/orbit.EOF"


def test_public_auxiliary_transfer_retries_then_checks_digest(monkeypatch, tmp_path):
    content = b"synthetic EOF fixture"
    source = aux_data.parse_auxiliary(
        {
            "url": "https://example.org/orbit.EOF",
            "filename": "orbit.EOF",
            "sha256": sha256(content).hexdigest(),
        },
        tmp_path,
    )
    responses = iter([503, 200])

    def open_fixture(url, timeout):
        if next(responses) == 503:
            raise HTTPError(url, 503, "test retry", {}, None)
        return PublicResponse(content)

    monkeypatch.setattr(aux_data, "urlopen", open_fixture)
    monkeypatch.setattr(aux_data.time, "sleep", lambda _: None)
    ledger = CostLedger("fixture", "hash")
    result = aux_data.stage_auxiliary(source, tmp_path / "orbits", ledger)
    assert result.path.read_bytes() == content
    assert ledger.stages[0].transferred_bytes == len(content)
    wall = ledger.download_time_sec
    aux_data.stage_auxiliary(source, result.path.parent, ledger)
    assert ledger.transfer_bytes == len(content)
    assert ledger.download_time_sec == wall
    assert ledger.stages[-1].kind == "compute"


@pytest.mark.parametrize("outcome", ["bad_checksum", "unauthorized"])
def test_auxiliary_failure_does_not_publish_or_retry(monkeypatch, tmp_path, outcome):
    source = aux_data.RemoteAuxiliary(Path("orbit.EOF"), "0" * 64, "https://example.org/orbit.EOF")
    calls = []

    def open_fixture(url, timeout):
        calls.append(url)
        if outcome == "unauthorized":
            raise HTTPError(url, 401, "fixture", {}, None)
        return PublicResponse(b"wrong content")

    monkeypatch.setattr(aux_data, "urlopen", open_fixture)
    with pytest.raises((ValueError, RuntimeError), match="SHA-256|HTTP 401"):
        aux_data.fetch_auxiliary(source, tmp_path / source.path, CostLedger("fixture", "hash"))
    assert len(calls) == 1
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "url, filename",
    [
        ("http://example.org/orbit.EOF", "orbit.EOF"),
        ("https://example.org/orbit.EOF?token=fixture", "orbit.EOF"),
        ("https://example.org/orbit.EOF", "../orbit.EOF"),
    ],
)
def test_auxiliary_spec_disallows_unsafe_sources(tmp_path, url, filename):
    with pytest.raises(ValueError):
        aux_data.parse_auxiliary({"url": url, "filename": filename, "sha256": "0" * 64}, tmp_path)


def test_epoch_checkpoint_reuses_only_intact_matching_safe(tmp_path, monkeypatch):
    from dhara_drishti.acquisition import burst_staging

    calls = []

    def fake_repackage(executable, group, root):
        calls.append(group)
        safe = root / "fixture.SAFE"
        safe.mkdir()
        (safe / "manifest.safe").write_bytes(b"synthetic SAFE")
        return safe

    monkeypatch.setattr(burst_staging, "repackage", fake_repackage)
    monkeypatch.setattr(burst_staging, "split_staging_available", lambda: False)
    target = tmp_path / "2020-01-01"
    ledger = CostLedger("fixture", "hash")
    first = burst_staging._stage_epoch("fixture", ("burst",), target, ledger)
    cached = burst_staging._stage_epoch("fixture", ("burst",), target, ledger)
    assert first == cached and len(calls) == 1
    assert ledger.download_bytes is None and ledger.download_time_sec is None
    with pytest.raises(ValueError, match="inventory does not match"):
        burst_staging._stage_epoch("fixture", ("another-burst",), target, ledger)
    (target / "fixture.SAFE" / "manifest.safe").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        burst_staging._stage_epoch("fixture", ("burst",), target, ledger)


@pytest.mark.parametrize(
    "prefix, satellite", [("AUX_POEORB", "S1A"), ("AUX_RESORB", "S1A"), ("AUX_POEORB", "S1B")]
)
def test_discover_precise_orbit_checks_product_and_spacecraft(monkeypatch, prefix, satellite):
    filename = (
        f"{satellite}_OPER_AUX_POEORB_OPOD_20230816T080815_V20230726T225942_20230728T005942.EOF"
    )
    url = f"https://s1-orbits.s3.amazonaws.com/{prefix}/{filename}"

    class Response(io.BytesIO):
        def geturl(self):
            return url

    monkeypatch.setattr(aux_data, "urlopen", lambda *args, **kwargs: Response())
    scene = "S1A_IW_SLC__1SDV_20230727T075102_20230727T075131_049606_05F70A_AE0A"
    if prefix == "AUX_POEORB" and satellite == "S1A":
        assert aux_data.discover_precise_asf_orbit(scene) == {"filename": filename, "url": url}
    else:
        with pytest.raises(ValueError):
            aux_data.discover_precise_asf_orbit(scene)


@pytest.mark.parametrize("bad_member", ["manifest", "annotation", "measurement"])
def test_safe_validation_rejects_wrong_payload(tmp_path, bad_member):
    from dhara_drishti.acquisition.burst_staging import _validate_safe_product

    (tmp_path / "annotation").mkdir()
    (tmp_path / "measurement").mkdir()
    members = {
        "manifest": tmp_path / "manifest.safe",
        "annotation": tmp_path / "annotation" / "burst.xml",
        "measurement": tmp_path / "measurement" / "burst.tiff",
    }
    for kind, path in members.items():
        path.write_bytes(b"II*\x00fixture" if kind == "measurement" else b"<fixture/>")
    _validate_safe_product(tmp_path)
    members[bad_member].write_bytes(b"unparseable member")
    with pytest.raises(ValueError, match="Malformed XML|Invalid TIFF"):
        _validate_safe_product(tmp_path)


@pytest.mark.parametrize("fail", [False, True])
def test_acquisition_only_command_records_attempt_without_preprocessing(
    tmp_path, monkeypatch, capsys, fail
):
    import json
    import runpy

    from dhara_drishti.acquisition import burst_staging

    city_path = tmp_path / "city.yaml"
    city_path.write_text(
        "city_id: testcity\naoi_bounds: [76,28,78,29]\nutm_epsg: 32643\nrelative_orbit: 1\n"
        "direction: ascending\nstart_date: 2020-01-01\nend_date: 2020-01-25\n"
    )
    raw = {
        "mode": "asf_tops_stack",
        "burst_groups": [
            [f"S1_1_IW1_{day}T000000_VV_TEST-BURST"] for day in ("20200101", "20200113", "20200125")
        ],
        "min_free_bytes": 1,
    }

    def asset(name):
        path = tmp_path / name
        path.write_bytes(b"synthetic test asset")
        return {"path": name, "sha256": sha256(path.read_bytes()).hexdigest()}

    raw.update(
        dem=asset("dem.wgs84"),
        dem_sidecars=[asset("dem.wgs84.xml"), asset("dem.wgs84.vrt")],
        orbits=[asset("orbit.EOF")],
        aux=[asset("calibration.zip")],
    )
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(raw))
    seen = []

    def fake_stage(plan, city, root, ledger):
        seen.append(root)
        if fail:
            raise RuntimeError("simulated staging failure")
        root.mkdir()
        manifest = root / "acquisition_manifest.json"
        manifest.write_text("{}")
        return burst_staging.StagedBurstInputs(root, plan, manifest)

    monkeypatch.setattr(burst_staging, "stage_bursts", fake_stage)
    script = Path(__file__).resolve().parents[1] / "scripts" / "stage_asf_inputs.py"
    main = runpy.run_path(str(script))["main"]
    workspace = tmp_path / "output"
    assert main([str(city_path), str(plan_path), str(workspace)]) == int(fail)
    report = Path(capsys.readouterr().out.strip())
    assert seen == [workspace / "safe"]
    assert report.parent.parent == workspace / "attempts"
    summary = json.loads(report.read_text())
    assert summary["status"] == ("FAILED" if fail else "COMPLETED")
    assert (report.parent / "stage_metrics.json").is_file()


def test_public_auxiliary_retries_transient_timeout_then_succeeds(monkeypatch, tmp_path):
    content = b"synthetic orbit after transient timeout"
    source = aux_data.parse_auxiliary(
        {
            "url": "https://example.org/orbit.EOF",
            "filename": "orbit.EOF",
            "sha256": sha256(content).hexdigest(),
        },
        tmp_path,
    )
    attempts = iter(["timeout", "ok"])

    def open_fixture(url, timeout):
        assert timeout >= 60
        if next(attempts) == "timeout":
            raise TimeoutError("transient read timeout")
        return PublicResponse(content)

    monkeypatch.setattr(aux_data, "urlopen", open_fixture)
    monkeypatch.setattr(aux_data.time, "sleep", lambda _: None)
    path = aux_data.fetch_auxiliary(source, tmp_path / "orbit.EOF", CostLedger("fixture", "hash"))
    assert path.read_bytes() == content


def test_load_input_manifest_allows_radar_geometry_staged_coreg(tmp_path):
    import json

    from dhara_drishti.acquisition.manifest import load_input_manifest

    coreg = tmp_path / "tops"
    slc = coreg / "merged" / "SLC" / "20200101" / "20200101.slc.full"
    slc.parent.mkdir(parents=True)
    slc.write_bytes(b"slc bytes")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "mode": "staged_coreg",
                "product_type": "SLC",
                "geometry": "radar",
                "city_id": "delhi_ncr",
                "relative_orbit": 27,
                "direction": "ascending",
                "crs_epsg": 32643,
                "transform": None,
                "coreg_dir": "tops",
                "epochs": [
                    {
                        "epoch_id": "20200101",
                        "acquisition_date": "2020-01-01",
                        "perp_baseline_m": 0.0,
                    },
                    {
                        "epoch_id": "20200113",
                        "acquisition_date": "2020-01-13",
                        "perp_baseline_m": 12.0,
                    },
                    {
                        "epoch_id": "20200125",
                        "acquisition_date": "2020-01-25",
                        "perp_baseline_m": -8.0,
                    },
                ],
                "artifacts": [
                    {
                        "path": "tops/merged/SLC/20200101/20200101.slc.full",
                        "sha256": sha256(slc.read_bytes()).hexdigest(),
                    }
                ],
            }
        )
    )
    city = CityConfig(
        "delhi_ncr",
        (77.0, 28.48, 77.13, 28.62),
        32643,
        27,
        "ascending",
        date(2020, 1, 1),
        date(2020, 1, 30),
    )
    loaded = load_input_manifest(manifest_path, city)
    assert loaded.transform is None
    assert loaded.coreg_dir == coreg.resolve()
