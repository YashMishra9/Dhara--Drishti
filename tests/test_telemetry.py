import csv
import io
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.request import urlopen
from zipfile import ZipFile

import pytest

from dhara_drishti.telemetry.manifest import TelemetryIOError, write_telemetry
from dhara_drishti.telemetry.profiler import CostLedger, profile_stage


def test_profile_child_and_capture_failed_stage(tmp_path):
    ledger = CostLedger("run", "hash")
    with profile_stage("fetch", tmp_path, ledger, module_id="MOD-03", kind="download"):
        pass
    with pytest.raises(RuntimeError):
        with profile_stage("compute", tmp_path, ledger, module_id="MOD-04"):
            with profile_stage("detail", tmp_path, ledger):
                subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "import time; blob=bytearray(20*1024**2); time.sleep(0.45)",
                    ],
                    check=True,
                )
                (tmp_path / "stage.out").write_bytes(b"output")
            raise RuntimeError("fixture failure")

    assert ledger.download_time_sec > 0
    assert ledger.compute_wall_sec >= 0.45
    assert ledger.compute_wall_sec == ledger.stage_wall_sec["compute"]
    stage = ledger.stages[-1]
    assert stage.status == "FAILED"
    assert stage.peak_rss_bytes > 20 * 1024**2
    assert stage.peak_disk_bytes == 6
    write_telemetry(tmp_path, ledger)
    assert len(json.loads((tmp_path / "stage_metrics.json").read_text())) == 3
    with (tmp_path / "cost_ledger.csv").open(newline="") as file:
        assert next(csv.DictReader(file))["run_id"] == "run"


def test_loopback_transfer_repackaging_trace(tmp_path):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("fixture.bin", b"cpu-only synthetic fixture")
    payload = buffer.getvalue()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    raw, scratch, retained = (tmp_path / name for name in ("raw", "scratch", "retained"))
    for folder in (raw, scratch, retained):
        folder.mkdir()
    events = tmp_path / "stage_events.jsonl"
    ledger = CostLedger(
        "trace",
        "hash",
        event_path=events,
        raw_dir=raw,
        scratch_dirs=(scratch,),
        retained_dir=retained,
    )
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            with profile_stage("transfer", tmp_path, ledger, module_id="MOD-03", kind="download"):
                with urlopen(f"http://127.0.0.1:{server.server_port}", timeout=5) as response:
                    received = response.read()
                ledger.record_transfer(len(received))
                (raw / "input.zip").write_bytes(received)
        finally:
            server.shutdown()
            thread.join()
    with profile_stage("repackage", tmp_path, ledger, module_id="MOD-03", kind="repackaging"):
        with ZipFile(raw / "input.zip") as archive:
            unpacked = archive.read("fixture.bin")
        (scratch / "fixture.bin").write_bytes(unpacked)
        (retained / "product.bin").write_bytes(unpacked)
    ledger.retained_output_gb = len(unpacked) / 1e9
    write_telemetry(tmp_path, ledger)

    assert ledger.download_time_sec > 0 and ledger.repackaging_wall_sec > 0
    assert ledger.stages[0].transferred_bytes == len(payload)
    assert ledger.compute_wall_sec == ledger.repackaging_wall_sec
    assert ledger.transfer_repackaging_separated
    assert ledger.raw_download_gb == ledger.raw_staged_gb == len(payload) / 1e9
    assert ledger.peak_scratch_gb == ledger.retained_output_gb == len(unpacked) / 1e9
    records = [json.loads(line) for line in events.read_text().splitlines()]
    assert [event["event"] for event in records] == ["started", "completed"] * 2
    assert all(record["run_id"] == "trace" and record["timestamp"] for record in records)


def test_missing_telemetry_directory_reports_io_error(tmp_path):
    with pytest.raises(TelemetryIOError, match="hardware_env.json"):
        write_telemetry(tmp_path / "missing", CostLedger("run", "hash"))


def test_unreadable_process_samples_stay_unknown(tmp_path, monkeypatch, caplog):
    import psutil

    class Unreadable:
        pid = 10

        def children(self, recursive):
            raise psutil.AccessDenied(pid=self.pid)

        def create_time(self):
            raise psutil.AccessDenied(pid=self.pid)

    monkeypatch.setattr(psutil, "Process", Unreadable)
    ledger = CostLedger("run", "hash")
    with profile_stage("test", tmp_path, ledger, module_id="MOD-02") as metrics:
        pass
    assert metrics.peak_rss_bytes is None
    assert metrics.cpu_sec is None
    assert metrics.incomplete_samples > 0
    assert json.loads(caplog.records[-1].message)["incomplete_samples"] > 0
