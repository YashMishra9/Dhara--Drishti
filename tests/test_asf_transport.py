"""Synthetic loopback tests of the instrumented burst2safe transport."""

import csv
import gzip
import json
from collections import Counter
from datetime import date
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace

import pytest

from dhara_drishti.acquisition import burst_staging
from dhara_drishti.acquisition.manifest import Artifact
from dhara_drishti.config import CityConfig
from dhara_drishti.telemetry.manifest import write_telemetry
from dhara_drishti.telemetry.profiler import CostLedger


@pytest.mark.parametrize("denied", [False, True])
def test_asf_staging_measures_response_bodies_and_safe_assembly(monkeypatch, tmp_path, denied):
    if not burst_staging.split_staging_available():
        pytest.skip("requires burst2safe and aiohttp with raw response counters")
    from burst2safe import download, safe, search, utils

    # Encoded network size differs from the decoded TIFF size and SAFE footprint.
    tiff = b"II*\x00" + b"synthetic raster fixture" * 4096
    xml = b"<fixture/>"
    encoded = gzip.compress(tiff, mtime=0)
    partial = b"truncated transfer"
    failed = b"access denied"
    calls = Counter()

    class FixtureHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            calls[self.path] += 1
            if self.path == "/auth":
                status, body, headers = 200, b"auth body", {}
                if self.headers.get("Authorization") != "Bearer synthetic-test-token":
                    status = 401
            elif self.path.startswith("/burst.tiff") and denied:
                status, body, headers = 403, failed, {}
            elif self.path.startswith("/burst.tiff") and calls[self.path] == 1:
                status, body, headers = 202, b"", {}
            elif self.path.startswith("/burst.tiff") and calls[self.path] == 2:
                status, body = 200, partial
                headers = {
                    "Content-Disposition": "attachment; filename=burst.tiff",
                    "Content-Length": str(len(partial) + 1),
                }
            elif self.path.startswith("/burst.tiff"):
                status, body = 200, encoded
                headers = {
                    "Content-Encoding": "gzip",
                    "Content-Disposition": "attachment; filename=burst.tiff",
                }
            else:
                status, body = 200, xml
                headers = {"Content-Disposition": "attachment; filename=metadata.xml"}
            self.send_response(status)
            # EOF delimits the successful bodies. The truncated response declares an extra byte.
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("EARTHDATA_TOKEN", "synthetic-test-token")
    base = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setattr(download, "COOKIE_URL", f"{base}/auth")
    monkeypatch.setattr(search, "find_bursts", lambda granules: granules)

    def fixture_infos(granules, directory):
        assert granules == ("fixture-burst",)
        return [
            SimpleNamespace(
                data_path=directory / "burst.tiff",
                metadata_path=directory / "scene_VV.xml",
                data_url=f"{base}/burst.tiff?secret=synthetic-query",
                metadata_url=f"{base}/scene/source/VV",
                add_shape_info=lambda: None,
                add_start_stop_utc=lambda: None,
            )
        ]

    monkeypatch.setattr(utils, "get_burst_infos", fixture_infos)

    class FixtureSafe:
        @staticmethod
        def check_group_validity(bursts):
            assert len(bursts) == 1

        def __init__(self, bursts, all_anns, directory):
            assert not all_anns
            self.burst = bursts[0]
            self.directory = directory

        def create_safe(self):
            product = self.directory / "fixture.SAFE"
            (product / "measurement").mkdir(parents=True)
            (product / "annotation").mkdir()
            (product / "manifest.safe").write_bytes(b"<manifest/>")
            assert self.burst.data_path.read_bytes() == tiff
            (product / "measurement" / "burst.tiff").write_bytes(tiff)
            (product / "annotation" / "burst.xml").write_bytes(
                self.burst.metadata_path.read_bytes()
            )
            return product

        def cleanup(self):
            self.burst.data_path.unlink()
            self.burst.metadata_path.unlink()

    monkeypatch.setattr(safe, "Safe", FixtureSafe)
    monkeypatch.setattr(burst_staging.shutil, "which", lambda _: "fixture")
    monkeypatch.setattr(
        burst_staging,
        "query_sar_inventory",
        lambda city: SimpleNamespace(
            catalog={"features": [{"properties": {"sceneName": "fixture-burst"}}]},
            nominal_days=12,
            gaps=(),
        ),
    )
    day = date(2020, 1, 1)
    city = CityConfig("fixture", (76, 28, 78, 29), 32643, 1, "ascending", day, date(2020, 2, 1))
    auxiliary = tmp_path / "fixture.dem"
    auxiliary.write_bytes(b"synthetic auxiliary")
    artifact = Artifact(auxiliary, sha256(auxiliary.read_bytes()).hexdigest())
    plan = burst_staging.BurstPlan((("fixture-burst",),), (day,), 1, "VV", artifact, (), (), (), 1)
    raw = tmp_path / "safe"
    raw.mkdir()
    target = raw / day.isoformat()
    ledger = CostLedger("fixture", "hash", raw_dir=raw, scratch_dirs=())
    try:
        if denied:
            with pytest.raises(
                RuntimeError, match=r"ASF burst access denied \(HTTP 403\)"
            ) as failure:
                burst_staging._stage_epoch("fixture", ("fixture-burst",), target, ledger)
            assert failure.value.__suppress_context__
            assert "secret" not in str(failure.value)
            assert not target.exists()
            assert set(tmp_path.iterdir()) == {raw, auxiliary}
            assert [stage.kind for stage in ledger.stages] == ["detail", "download"]
            assert ledger.stages[-1].status == "FAILED"
            assert calls["/auth"] == 1
            return

        staged = burst_staging.stage_bursts(plan, city, raw, ledger)
        first = json.loads(staged.manifest_path.read_text())
        cached_ledger = CostLedger("cache-fixture", "hash")
        cached_staged = burst_staging.stage_bursts(plan, city, raw, cached_ledger)
        cached = json.loads(cached_staged.manifest_path.read_text())
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

    assert cached["files"] == first["files"]
    assert first["burst_transfer_bytes"] == first["download_bytes"] == ledger.download_bytes
    assert cached["burst_transfer_bytes"] == cached["download_bytes"] == 0
    assert cached["reused_epochs"] == [day.isoformat()]
    assert cached_ledger.download_time_sec == cached_ledger.repackaging_wall_sec == 0
    assert calls["/auth"] == 1 and calls["/burst.tiff?secret=synthetic-query"] == 3
    assert calls["/scene/source/VV"] == 1
    assert [stage.kind for stage in ledger.stages] == [
        "compute",
        "detail",
        "download",
        "repackaging",
        "compute",
        "compute",
    ]
    download_stage, assembly_stage = ledger.stages[2:4]
    assert download_stage.wall_sec > 0 and assembly_stage.wall_sec > 0
    assert download_stage.transferred_bytes == len(encoded) + len(xml) + len(partial)
    assert download_stage.peak_disk_bytes == len(tiff) + len(xml)
    assert download_stage.peak_raw_bytes == 0
    assert assembly_stage.transferred_bytes is None
    write_telemetry(tmp_path, ledger)
    with (tmp_path / "cost_ledger.csv").open(newline="") as stream:
        row = next(csv.DictReader(stream))
    assert int(row["download_bytes"]) == download_stage.transferred_bytes
    assert float(row["download_time_sec"]) == download_stage.wall_sec
    assert float(row["repackaging_wall_sec"]) == assembly_stage.wall_sec
