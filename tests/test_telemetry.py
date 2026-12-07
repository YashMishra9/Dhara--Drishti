import csv
import json
import subprocess
import sys

import pytest

from dhara_drishti.telemetry.manifest import write_telemetry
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
