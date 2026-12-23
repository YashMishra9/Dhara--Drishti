from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

from dhara_drishti.api import (
    ApiDataError,
    ApiNotFoundError,
    DharaDataService,
    GeoJsonValidationError,
    InMemoryAreaCache,
    JobConflictError,
    JobUnauthorizedError,
    PostgresSpatialAuditStore,
    ProcessingJobManager,
    RedisAreaCache,
    latlon_to_utm43n,
    polygon_area_m2,
    utm43n_to_latlon,
    validate_geojson_geometry,
)
from dhara_drishti.api.app import create_app


def test_transport_limits_and_private_errors(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from dhara_drishti.api.app import create_app

    origin = "https://viewer.example"
    monkeypatch.setenv("DHARA_CORS_ORIGINS", origin)
    monkeypatch.setenv("DHARA_JOBS_ROOT", str(tmp_path))
    client = TestClient(create_app(rate_limit_per_min=4), headers={"Origin": origin})
    assert client.get("/api/v1/jobs").headers["cache-control"] == "no-store"
    for route in ("area-analysis", "reports"):
        response = client.post(
            "/api/v1/" + route,
            json={
                "cityId": "private-value",
                "geometry": {"type": "Point", "coordinates": [77, 28]},
            },
        )
        assert response.status_code == 422
        assert "private-value" not in response.text
    oversized = client.post(
        "/api/v1/area-analysis",
        content=iter([b" " * 500001, b" " * 500001]),
        headers={"Content-Type": "application/json"},
    )
    assert oversized.status_code == 413
    blocked = client.get("/api/v1/health")
    assert blocked.status_code == 429
    assert blocked.headers["access-control-allow-origin"] == origin
    assert "Retry-After" in blocked.headers["access-control-expose-headers"]
    assert int(blocked.headers["retry-after"]) > 0
    assert blocked.headers["cache-control"] == "no-store"
    assert blocked.headers["x-content-type-options"] == "nosniff"


def test_utm43n_roundtrip_and_geojson_validation() -> None:
    lat, lon = 28.523099295, 77.073168318
    ex, ny = latlon_to_utm43n(lat, lon)
    rlat, rlon = utm43n_to_latlon(ex, ny)
    assert rlat == pytest.approx(lat, abs=1e-8)
    assert rlon == pytest.approx(lon, abs=1e-8)
    assert 700_000 < ex < 706_000
    assert 3_156_000 < ny < 3_158_000

    valid_poly = validate_geojson_geometry(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [77.06, 28.51],
                                [77.08, 28.51],
                                [77.08, 28.53],
                                [77.06, 28.53],
                                [77.06, 28.51],
                            ]
                        ],
                    },
                }
            ],
        }
    )
    assert valid_poly["type"] == "Polygon"
    assert polygon_area_m2(valid_poly["coordinates"]) > 4_000_000

    with pytest.raises(GeoJsonValidationError, match="crs"):
        validate_geojson_geometry(
            {
                "type": "Point",
                "crs": {"type": "name", "properties": {"name": "EPSG:32643"}},
                "coordinates": [77.07, 28.52],
            }
        )

    # Bow-tie self-intersecting polygon must fail cleanly
    with pytest.raises(GeoJsonValidationError, match="self-intersecting"):
        validate_geojson_geometry(
            {
                "type": "Polygon",
                "coordinates": [
                    [
                        [77.0, 28.5],
                        [77.1, 28.6],
                        [77.1, 28.5],
                        [77.0, 28.6],
                        [77.0, 28.5],
                    ]
                ],
            }
        )

    # Hole outside outer ring must fail
    with pytest.raises(GeoJsonValidationError, match="outer ring"):
        validate_geojson_geometry(
            {
                "type": "Polygon",
                "coordinates": [
                    [[77.0, 28.5], [77.05, 28.5], [77.05, 28.55], [77.0, 28.55], [77.0, 28.5]],
                    [[77.2, 28.5], [77.21, 28.5], [77.21, 28.51], [77.2, 28.51], [77.2, 28.5]],
                ],
            }
        )


def test_data_service_cities_hotspots_experiments_and_area_reports() -> None:
    svc = DharaDataService()
    health = svc.get_health()
    assert health["status"] == "ok"
    assert "delhi_ncr" in health["cities_indexed"]

    cities = {c["city_id"]: c for c in svc.list_cities()["cities"]}
    assert cities["delhi_ncr"]["full_b0_ready"] is True
    for city, point in [("ahmedabad", [72.58, 23.05]), ("kolkata", [88.37, 22.55])]:
        product = svc._entries.get(city)
        assert cities[city]["full_b0_ready"] is (product is not None)
        if product:
            assert svc.get_deformation(city)["run_id"] == product["meta"]["run_id"]
            assert (
                svc.analyze_area({"type": "Point", "coordinates": point}, city)["dataset"]
                == product["dataset"]
            )
        else:
            with pytest.raises(ApiDataError, match="unavailable"):
                svc.get_deformation(city)
            with pytest.raises(ApiDataError, match="released full B0"):
                svc.analyze_area({"type": "Point", "coordinates": point}, city)
    with pytest.raises(ApiNotFoundError):
        svc.get_city_summary("mumbai")

    hs = svc.get_hotspots("delhi_ncr", sign="subsidence")
    assert hs["count"] == 24
    ts = svc.get_timeseries("delhi_ncr", "NEG-01")
    assert ts["epoch_count"] == 61
    exps = svc.get_experiments(gate_verdict="FAIL")
    assert exps["quality_gate_pass_count"] == 0
    assert exps["filtered_count"] == 8

    # Point query inside Kapashera NEG-01 peak
    pt = svc.analyze_area({"type": "Point", "coordinates": [77.07316832, 28.52309929]})
    assert pt["valid"] > 0
    if pt["spatial_support"] == "native_38_7m_pixels":
        assert pt["velocity"]["mean"] == pytest.approx(-83.92, abs=0.1)

    # Outside raster must return outside_coverage with None velocity
    out = svc.analyze_area({"type": "Point", "coordinates": [77.0, 28.0]})
    assert out["status"] == "outside_coverage"
    assert out["velocity"] is None

    # Polygon with interior hole must have strictly fewer valid pixels than full rectangle
    rect_coords = [
        [77.061, 28.515],
        [77.081, 28.515],
        [77.081, 28.530],
        [77.061, 28.530],
        [77.061, 28.515],
    ]
    hole_coords = [
        [77.069, 28.520],
        [77.075, 28.520],
        [77.075, 28.526],
        [77.069, 28.526],
        [77.069, 28.520],
    ]
    full_poly = svc.analyze_area({"type": "Polygon", "coordinates": [rect_coords]})
    hole_poly = svc.analyze_area({"type": "Polygon", "coordinates": [rect_coords, hole_coords]})
    assert hole_poly["valid"] < full_poly["valid"]

    # Also verify ~700m grid fallback mode (used when sparse native-b0 tiles are absent)
    svc._native_index = None
    fb_pt = svc.analyze_area({"type": "Point", "coordinates": [77.07316832, 28.52309929]})
    assert fb_pt["spatial_support"] == "grid_700m_fallback"
    assert fb_pt["valid"] > 0
    fb_poly = svc.analyze_area({"type": "Polygon", "coordinates": [rect_coords]})
    assert fb_poly["spatial_support"] == "grid_700m_fallback"
    assert fb_poly["valid"] > 0

    # Bilingual report parity check
    _, rep_json = svc.build_area_report(
        geometry_payload={"type": "Polygon", "coordinates": [rect_coords]},
        language="hi",
        report_format="json",
    )
    assert rep_json["summary"]["valid"] == fb_poly["valid"]
    assert rep_json["summary"]["velocity"]["mean"] == pytest.approx(fb_poly["velocity"]["mean"])
    mime_md, md_hi = svc.build_area_report(
        area_id="NEG-01", language="hi", report_format="markdown"
    )
    assert mime_md.startswith("text/markdown")
    assert "61-तिथि" in md_hi
    assert "3.8236" in md_hi


def test_processing_job_manager_auth_preflight_conflict_cancel_resume(tmp_path: Path) -> None:
    class _FakeProc:
        def __init__(self) -> None:
            self.returncode: int | None = None

        def poll(self) -> int | None:
            return self.returncode

        def terminate(self) -> None:
            self.returncode = -15

        def kill(self) -> None:
            self.returncode = -9

        def wait(self, timeout: float | None = None) -> int:
            return self.returncode if self.returncode is not None else -15

    # Unconfigured token must fail closed
    locked = ProcessingJobManager(
        repo_root=Path(__file__).resolve().parents[1],
        jobs_root=tmp_path / "locked",
        runner_token="",
    )
    with pytest.raises(JobUnauthorizedError):
        locked.authorize("Bearer anything")

    spawned: list[list[str]] = []

    def fake_spawn(cmd: list[str], _dir: Path) -> _FakeProc:
        spawned.append(cmd)
        return _FakeProc()

    import shutil

    from scripts.prepare_cpu_fixture import prepare

    shutil.copytree(Path(__file__).resolve().parents[1] / "configs", tmp_path / "configs")
    prepare(tmp_path / "tmp/processing-inputs/bowl")
    mgr = ProcessingJobManager(
        repo_root=tmp_path,
        jobs_root=tmp_path / "jobs",
        runner_token="secret-test-token",
        spawn_fn=fake_spawn,
    )
    with pytest.raises(JobUnauthorizedError):
        mgr.authorize("Bearer wrong")
    mgr.authorize("Bearer secret-test-token")

    pre = mgr.preflight_job(city_id="delhi_ncr", experiment_id="baseline_b0")
    assert pre["city_id"] == "delhi_ncr"
    assert pre["config_hash"]
    assert pre["ram_total_gb"] > 0

    job = mgr.submit_job(
        city_id="delhi_ncr",
        experiment_id="baseline_b0",
        idempotency_key="req-001",
        dry_run=True,
    )
    assert job["status"] == "COMPLETED"

    with pytest.raises(JobConflictError, match="Duplicate"):
        mgr.submit_job(
            city_id="delhi_ncr",
            experiment_id="baseline_b0",
            idempotency_key="req-001",
            dry_run=True,
        )

    # Real non-dry-run submission uses MOD-07 script via fake_spawn and supports cancel + resume
    running = mgr.submit_job(
        city_id="synthetic",
        experiment_id="cpu_fixture",
        overrides={"max_temporal_days": 72},
        idempotency_key="req-002",
        dry_run=False,
    )
    assert running["status"] == "RUNNING"
    assert len(spawned) == 1
    assert Path(spawned[0][1]).name == "run_pipeline.py"

    # Active identical config_hash must conflict
    with pytest.raises(JobConflictError, match="already running"):
        mgr.submit_job(
            city_id="synthetic",
            experiment_id="cpu_fixture",
            overrides={"max_temporal_days": 72},
            idempotency_key="req-003",
            dry_run=False,
        )

    cancelled = mgr.cancel_job(running["job_id"])
    assert cancelled["status"] == "CANCELLED"

    resumed = mgr.resume_job(running["job_id"])
    assert resumed["resumed_from_job_id"] == running["job_id"]
    assert resumed["config_hash"] == running["config_hash"]


def test_fastapi_http_contract_routes(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    def noop_spawn(cmd: list[str], job_dir: Path) -> Any:
        # Execute trivial instant zero-exit Python subprocess
        import subprocess

        return subprocess.Popen([sys.executable, "-c", "print('ok')"], cwd=str(job_dir))

    repo = Path(__file__).resolve().parents[1]
    mgr = ProcessingJobManager(
        repo_root=repo,
        jobs_root=tmp_path / "http_jobs",
        runner_token="ci-token",
        spawn_fn=noop_spawn,
    )
    client = TestClient(create_app(repo_root=repo, job_manager=mgr))

    assert client.get("/api/v1/health").status_code == 200
    deformation = client.get("/api/v1/deformation")
    assert deformation.status_code == 200
    assert deformation.json()["nodata_value"] is None
    assert deformation.json()["quality_mask"] == {"valid": 1, "excluded": 0, "nodata": 255}
    assert client.get("/api/v1/cities").json()["count"] == 3
    assert client.get("/api/v1/cities/unknown/summary").status_code == 404
    for city in ("ahmedabad", "kolkata"):
        response = client.get("/api/v1/deformation", params={"city_id": city})
        if client.get(f"/api/v1/cities/{city}/summary").json()["full_b0_ready"]:
            assert response.status_code == 200 and response.json()["city_id"] == city
        else:
            assert response.status_code == 422
    assert client.get("/api/v1/hotspots?sign=subsidence").json()["count"] == 24
    assert client.get("/api/v1/timeseries?area_id=POS-01").json()["epoch_count"] == 61
    assert client.get("/api/v1/experiments?scope=d3&verdict=FAIL").json()["filtered_count"] >= 7

    bad_geo = client.post(
        "/api/v1/area-analysis",
        json={"city_id": "delhi_ncr", "geometry": {"type": "Point", "coordinates": [200, 28]}},
    )
    assert bad_geo.status_code == 422

    ok_pt = client.post(
        "/api/v1/area-analysis",
        json={
            "city_id": "delhi_ncr",
            "geometry": {"type": "Point", "coordinates": [77.07316832, 28.52309929]},
        },
    )
    assert ok_pt.status_code == 200
    assert ok_pt.json()["valid"] >= 1

    rep_csv = client.post(
        "/api/v1/reports",
        json={"city_id": "delhi_ncr", "area_id": "NEG-01", "language": "en", "format": "csv"},
    )
    assert rep_csv.status_code == 200
    assert "text/csv" in rep_csv.headers["content-type"]
    assert "Delhi NCR" in rep_csv.text or "delhi_ncr" in rep_csv.text

    rep_pdf = client.post(
        "/api/v1/reports",
        json={"city_id": "delhi_ncr", "area_id": "NEG-01", "language": "en", "format": "pdf"},
    )
    assert rep_pdf.status_code == 200
    assert rep_pdf.headers["content-type"] == "application/pdf"
    assert rep_pdf.content.startswith(b"%PDF-1.4")
    assert b"%%EOF" in rep_pdf.content[-32:]
    assert b"NEG-01" in rep_pdf.content or b"Kapashera" in rep_pdf.content

    # Unauthorised caller must be blocked cleanly from job execution
    assert (
        client.post(
            "/api/v1/jobs", json={"city_id": "delhi_ncr", "experiment_id": "baseline_b0"}
        ).status_code
        == 403
    )

    created = client.post(
        "/api/v1/jobs",
        headers={"Authorization": "Bearer ci-token"},
        json={
            "city_id": "delhi_ncr",
            "experiment_id": "baseline_b0",
            "idempotency_key": "k1",
            "dry_run": True,
        },
    )
    assert created.status_code == 201
    jid = created.json()["job_id"]
    assert (
        client.get(f"/api/v1/jobs/{jid}", headers={"Authorization": "Bearer ci-token"}).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/jobs",
            headers={"Authorization": "Bearer ci-token"},
            json={
                "city_id": "delhi_ncr",
                "experiment_id": "baseline_b0",
                "idempotency_key": "k1",
                "dry_run": True,
            },
        ).status_code
        == 409
    )


def test_optional_cache_and_postgis_audit_backends() -> None:
    cache = InMemoryAreaCache(max_entries=16)
    executed: list[tuple[str, tuple[Any, ...]]] = []

    class _FakeCursor:
        def __enter__(self) -> "_FakeCursor":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
            executed.append((sql, params))

    class _FakeConn:
        def __enter__(self) -> "_FakeConn":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def cursor(self) -> _FakeCursor:
            return _FakeCursor()

        def commit(self) -> None:
            return None

    store = PostgresSpatialAuditStore(
        "postgresql://dhara:pw@localhost:5432/dhara_drishti",
        connect_fn=lambda _url: _FakeConn(),
    )
    store.ensure_schema()
    svc = DharaDataService(cache=cache, audit_store=store)
    health = svc.get_health()
    assert health["cache_backend"] == "memory"
    assert health["audit_backend"] == "postgis"

    pt = {"type": "Point", "coordinates": [77.07316832, 28.52309929]}
    first = svc.analyze_area(pt, city_id="delhi_ncr")
    assert cache.misses == 1
    assert cache.hits == 0
    assert len(executed) == 2  # ensure_schema + INSERT

    second = svc.analyze_area(pt, city_id="delhi_ncr")
    assert cache.hits == 1
    assert second == first

    fake_redis_store: dict[str, str] = {}

    class _FakeRedis:
        def get(self, k: str) -> str | None:
            return fake_redis_store.get(k)

        def setex(self, k: str, _ttl: int, v: str) -> None:
            fake_redis_store[k] = v

    rcache = RedisAreaCache("redis://localhost:6379/0", client=_FakeRedis())
    svc_r = DharaDataService(cache=rcache)
    assert svc_r.analyze_area(pt, city_id="delhi_ncr")["valid"] == first["valid"]
    assert fake_redis_store
    assert svc_r.analyze_area(pt, city_id="delhi_ncr")["valid"] == first["valid"]


def test_native_tile_failure_is_not_masked_data(tmp_path: Path) -> None:
    service = DharaDataService()
    service.native_dir = tmp_path
    digest = "a" * 64
    service._native_index = {"tiles": {"0-0": digest}}
    with pytest.raises(FileNotFoundError):
        service._load_native_tile("0-0")
    (tmp_path / f"{digest}.bin").write_bytes(bytes(16))
    with pytest.raises(OSError, match="integrity"):
        service._load_native_tile("0-0")
    assert service._load_native_tile("1-1") == {}


def test_native_region_map_parity() -> None:
    from dhara_drishti.api.service import _build_histogram

    ring = [[77.061, 28.515], [77.081, 28.526], [77.064, 28.53], [77.061, 28.515]]
    assert polygon_area_m2([ring]) == pytest.approx(1450298.018, abs=0.01)
    assert _build_histogram([0.0, 0.0], 10) == [2]


def test_unavailable_database_prevents_readiness_and_cache(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from dhara_drishti.api.app import create_app

    attempts = []

    def fail(*args, **kwargs):
        attempts.append(True)
        raise OSError("private connection data")

    audit = PostgresSpatialAuditStore("unused", connect_fn=fail)
    service = DharaDataService(audit_store=audit)
    client = TestClient(create_app(data_service=service))
    assert client.get("/api/v1/ready").status_code == 503
    attempts.clear()
    for _ in range(2):
        res = client.post(
            "/api/v1/area-analysis",
            json={"geometry": {"type": "Point", "coordinates": [77.07316832, 28.52309929]}},
        )
        assert res.status_code == 503 and "private" not in res.text
    assert len(attempts) == 2
    monkeypatch.setenv("DHARA_CORS_ORIGINS", "*")
    with pytest.raises(ValueError, match="origins"):
        create_app()


def test_crossing_and_nested_holes_rejected():
    square = [[77, 28], [78, 28], [78, 29], [77, 29], [77, 28]]
    hole = [[77.1, 28.1], [77.8, 28.1], [77.8, 28.8], [77.1, 28.1]]
    for holes in [
        [[[77.1, 28.1], [78.1, 28.1], [77.5, 28.5], [77.1, 28.1]]],
        [hole, [[77.5, 28.2], [77.6, 28.2], [77.6, 28.3], [77.5, 28.2]]],
    ]:
        with pytest.raises(GeoJsonValidationError):
            validate_geojson_geometry({"type": "Polygon", "coordinates": [square, *holes]})


def test_area_cache_expiry_and_release_isolation(monkeypatch):
    from dhara_drishti.api import storage

    cache = InMemoryAreaCache()
    geometry = {"type": "Point", "coordinates": [77, 28]}
    key = storage.build_area_cache_key("city", "run", "native", geometry)
    assert key != storage.build_area_cache_key("city", "next", "native", geometry)
    assert key != storage.build_area_cache_key("city", "run", "grid", geometry)
    monkeypatch.setattr(storage.time, "monotonic", lambda: 100)
    cache.set(key, {"valid": 1}, ttl_sec=2)
    copy = cache.get(key)
    assert copy is not None
    copy["valid"] = 0
    assert cache.get(key) == {"valid": 1}
    monkeypatch.setattr(storage.time, "monotonic", lambda: 102)
    assert cache.get(key) is None
    # Mirror the six cold waves in the ARM drill and check actual eviction.
    for i in range(288):
        cache.set(str(i), {"valid": i})
    assert [i for i in range(288) if cache.get(str(i)) is not None] == list(range(32, 288))


@pytest.mark.parametrize("contents", ["{", "[]", '{"key":{"job_id":"different"}}'])
def test_corrupt_registry_is_preserved(tmp_path, contents):
    registry = tmp_path / "jobs_registry.json"
    registry.write_text(contents, encoding="utf-8")
    with pytest.raises(OSError, match="job registry"):
        ProcessingJobManager(tmp_path, jobs_root=tmp_path)
    assert registry.read_text(encoding="utf-8") == contents
