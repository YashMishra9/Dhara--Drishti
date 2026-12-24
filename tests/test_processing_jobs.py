"""Bounded MOD-07 jobs. Synthetic input throughout, no acquisition or external tools."""

import hashlib
import json
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import psutil
import pytest

from dhara_drishti.api.jobs import JobConflictError, ProcessingJobManager, _stop_tree
from dhara_drishti.config import ConfigValidationError
from scripts.prepare_cpu_fixture import prepare

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def case(monkeypatch):
    monkeypatch.delenv("DHARA_DRY_RUN_ONLY", raising=False)
    base = ROOT / "tmp/processing-inputs"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as location:
        tmp_path = Path(location)
        path = prepare(tmp_path)
        mgr = ProcessingJobManager(ROOT, tmp_path / "jobs", runner_token="test-only")
        args = dict(
            city_id="synthetic",
            experiment_id="cpu_fixture",
            input_manifest=path.relative_to(ROOT).as_posix(),
        )
        yield mgr, path, args
        for proc in list(mgr._procs.values()):
            if proc.poll() is None:
                _stop_tree(proc)
        # Drain local and reattached 200 ms watchdogs before removing the volume.
        time.sleep(0.3)


def until(func):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if result := func():
            return result
        time.sleep(0.005)
    pytest.fail("Worker timed out")


def finish(mgr, job):
    key = job["job_id"]
    until(lambda: mgr.get_job(key)["status"] != "RUNNING")
    return mgr.get_job(key)


def test_offline_gate(case, monkeypatch):
    mgr, path, args = case
    pre = mgr.preflight_job(**args)
    assert pre["ready"] and pre["input_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(JobConflictError, match="Preflight changed"):
        mgr.submit_job(**args, expected_input_sha256="0" * 64)
    for update in (
        dict(city_id="../synthetic"),
        dict(experiment_id="cpu_fixture; echo"),
        dict(input_manifest="../inputs.json"),
        dict(input_manifest="configs/inputs.json"),
        dict(overrides={"unwrapper": "custom"}),
        dict(overrides={"max_temporal_days": "72;exit"}),
    ):
        with pytest.raises(ConfigValidationError):
            mgr.submit_job(**(args | update))
    assert not mgr.preflight_job(**args, min_free_bytes=10**18)["ready"]
    with monkeypatch.context() as patch:
        patch.setattr(psutil, "cpu_count", lambda **kw: 0)
        patch.setattr(
            psutil, "virtual_memory", lambda: type("Memory", (), {"total": 100, "available": 1})
        )
        assert len(mgr.preflight_job(**args)["errors"]) == 2
    with pytest.raises(JobConflictError):
        mgr.submit_job(city_id="delhi_ncr", experiment_id="baseline_b0")
    path.write_text(path.read_text().replace('"sha256": "', '"sha256": "0'))
    with pytest.raises(JobConflictError):
        mgr.submit_job(**args)
    path.unlink()
    with pytest.raises(JobConflictError):
        mgr.submit_job(**args)
    assert mgr.list_jobs() == []


def test_resume_actual_unwrap_and_restore_history(case):
    tmp_path = case[1].parent
    mgr, path, args = case
    # Give cancellation a meaningful inversion window even without optional GeoTIFF I/O.
    cube = path.parent / "cube.npy"
    np.save(cube, np.repeat(np.repeat(np.load(cube), 3, axis=1), 3, axis=2))
    raw = json.loads(path.read_bytes())
    raw["artifacts"][0]["sha256"] = hashlib.sha256(cube.read_bytes()).hexdigest()
    path.write_text(json.dumps(raw))
    job = mgr.submit_job(**args)
    key = job["job_id"]
    work = until(lambda: next((mgr.jobs_root / key).glob("*/*/*/*/checkpoint.json"), None)).parent
    cancelled = mgr.cancel_job(key)
    assert cancelled["resume_stage"] == "estimate_deformation"
    assert not psutil.pid_exists(job["pid"])
    checkpoint = work / "unwrap.npz"
    content = checkpoint.read_bytes()
    checkpoint.write_bytes(content + b"!")  # corrupt only this test's private copy
    with pytest.raises(JobConflictError):
        mgr.resume_job(key)
    checkpoint.write_bytes(content)
    receipt = work / "checkpoint.json"
    receipt_bytes = receipt.read_bytes()
    receipt.write_bytes(receipt_bytes[:10])
    with pytest.raises(JobConflictError):
        mgr.resume_job(key)
    receipt.write_bytes(receipt_bytes)
    original = path.read_bytes()
    path.write_bytes(original + b" ")
    with pytest.raises(JobConflictError):
        mgr.resume_job(key)
    path.write_bytes(original)
    restarted = ProcessingJobManager(ROOT, mgr.jobs_root)
    job = restarted.resume_job(key)
    with pytest.raises(JobConflictError):
        mgr.resume_job(key)
    result = finish(restarted, job)
    assert result["status"] == "COMPLETED", result.get("failure")
    steps = result["telemetry"]["stages_completed"]
    assert "restore_unwrap" in steps and "interferometry_and_unwrap" not in steps
    assert checkpoint.read_bytes() == content
    backup = shutil.copytree(mgr.jobs_root, tmp_path / "backup")
    restored = ProcessingJobManager(ROOT, shutil.copytree(backup, tmp_path / "restored"))
    assert restored.get_job(key)["successor"] == result["job_id"]
    artifact = restored.artifact(result["job_id"], "arrays_npz")
    with np.load(artifact, allow_pickle=False) as arrays:
        assert np.min(arrays["velocity_los_mmyr"]) == pytest.approx(-35, abs=1)
    artifact.write_bytes(b"changed")
    with pytest.raises(JobConflictError):
        restored.artifact(result["job_id"], "arrays_npz")


def test_concurrency_and_interruption(case):
    mgr, _, args = case
    other = ProcessingJobManager(ROOT, mgr.jobs_root)

    def attempt(call):
        try:
            return call()
        except JobConflictError:
            return None

    with ThreadPoolExecutor(2) as pool:
        jobs = list(pool.map(lambda m: attempt(lambda: m.submit_job(**args)), [mgr, other]))
        (job,) = [j for j in jobs if j]
        key = job["job_id"]
        replies = list(pool.map(lambda m: attempt(lambda: m.cancel_job(key)), [mgr, other]))
        assert [j["status"] for j in replies if j] == ["CANCELLED"]
    resumed = mgr.resume_job(key)
    worker = mgr._procs[resumed["job_id"]]
    worker.kill()
    worker.wait(timeout=5)
    assert (
        ProcessingJobManager(ROOT, mgr.jobs_root).get_job(resumed["job_id"])["status"] == "FAILED"
    )
    assert not psutil.pid_exists(worker.pid)


def test_interrupted_worker_publication_stops_untracked_child(case, monkeypatch):
    mgr, _, args = case
    replace = Path.replace
    started = []

    def interrupt(path, target):
        if target == mgr.registry_path and mgr._procs:
            started.extend(mgr._procs.values())
            raise OSError("simulated interrupted registry replacement")
        return replace(path, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", interrupt)
        with pytest.raises(OSError, match="interrupted registry"):
            mgr.submit_job(**args)
    (proc,) = started
    assert proc.poll() is not None
    recovered = ProcessingJobManager(ROOT, mgr.jobs_root)
    (job,) = recovered.list_jobs()
    assert job["status"] == "FAILED" and job["resume_stage"] == "verify_inputs"
    assert not psutil.pid_exists(proc.pid)


@pytest.mark.parametrize("limit", ["MAX_RAM", "MAX_SECONDS", "MAX_DISK"])
def test_enforce_limits_on_real_worker(case, monkeypatch, limit):
    mgr, _, args = case
    # Cross the real watchdog boundary without consuming scarce resources.
    monkeypatch.setattr("dhara_drishti.api.jobs." + limit, 1 if limit != "MAX_SECONDS" else 0)
    job = mgr.submit_job(**args)
    result = finish(mgr, job)
    assert result["status"] == "FAILED" and "limit" in result["failure"]
    assert not psutil.pid_exists(job["pid"])


def test_contended_claim_resume_and_cancel(case):
    mgr, _, args = case
    managers = [mgr] + [ProcessingJobManager(ROOT, mgr.jobs_root) for _ in range(3)]

    def race(call):
        def attempt(manager):
            try:
                return call(manager)
            except JobConflictError:
                return None

        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(attempt, managers * 2))
        (winner,) = [job for job in results if job]
        return winner

    try:
        job = race(lambda m: m.submit_job(**args, idempotency_key="one-claim"))
        key = job["job_id"]
        assert race(lambda m: m.cancel_job(key))["status"] == "CANCELLED"
        successor = race(lambda m: m.resume_job(key))
        assert successor["resumed_from_job_id"] == key
        result = finish(mgr, successor)
        assert result["status"] == "COMPLETED", (
            result.get("failure"),
            result.get("exit_code"),
            result["telemetry"],
        )
        assert len(mgr.list_jobs()) == 2
    finally:
        for m in managers:
            for proc in list(m._procs.values()):
                if proc.poll() is None:
                    _stop_tree(proc)


def test_reattached_worker_exit_during_sampling(case, monkeypatch):
    mgr, _, args = case
    observer = ProcessingJobManager(ROOT, mgr.jobs_root)
    job = mgr.submit_job(**args)
    proc = mgr._procs[job["job_id"]]
    children = psutil.Process.children

    def final_sample(process, *args, **kwargs):
        if process.pid == proc.pid and process is not proc:
            # Hold the registry lock through actual exit. The second manager
            # cannot poll a subprocess owned by the first.
            assert proc.wait(timeout=40) == 0
            raise psutil.NoSuchProcess(process.pid)
        return children(process, *args, **kwargs)

    monkeypatch.setattr(psutil.Process, "children", final_sample)
    result = observer.get_job(job["job_id"])
    assert result["status"] == "COMPLETED" and result["result"]["valid_pixels"] > 0


def test_cleanup_descendants(tmp_path):
    marker = tmp_path / "pid"
    script = "import subprocess,sys,time,pathlib; c=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)']);pathlib.Path(sys.argv[1]).write_text(str(c.pid));time.sleep(30)"
    parent = psutil.Popen([sys.executable, "-c", script, str(marker)])
    try:
        child = psutil.Process(int(until(lambda: marker.is_file() and marker.read_text())))
    finally:
        _stop_tree(parent)
    assert not child.is_running() or child.status() == psutil.STATUS_ZOMBIE
    assert psutil.Process().is_running()


def test_real_api_outputs_and_failure(case):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from dhara_drishti.api.app import create_app

    mgr, path, args = case
    client = TestClient(create_app(job_manager=mgr))
    url = "/api/v1/jobs"
    for endpoint in ("", "/preflight", "/invalid/resume", "/invalid/cancel"):
        assert client.post(url + endpoint, json=args).status_code == 403
    client.headers["Authorization"] = "Bearer test-only"
    assert client.post(url, json=args | {"command": "no"}).status_code == 422
    assert client.get(url + "/unknown").status_code == 404
    response = client.post(url, json=args)
    assert response.status_code == 201
    job = finish(mgr, response.json())
    summary = next((mgr.jobs_root / job["job_id"]).rglob("run_summary.json"), None)
    assert job["status"] == "COMPLETED", (
        job.get("failure"),
        job.get("exit_code"),
        job["telemetry"].get("last_stage"),
        json.loads(summary.read_bytes()).get("error_message") if summary else None,
    )
    assert job["result"]["valid_pixels"] > 0
    assert job["telemetry"]["cpu_sec"] is not None and job["telemetry"]["peak_rss_gb"] > 0
    link = url + "/" + job["job_id"]
    assert client.post(link + "/cancel").status_code == 409
    assert client.post(link + "/resume").status_code == 409
    assert client.get(link + "/artifacts/config").status_code == 404
    data = client.get(link + "/artifacts/arrays_npz")
    assert (
        data.status_code == 200
        and hashlib.sha256(data.content).hexdigest()
        == job["result"]["artifacts"]["arrays_npz"]["sha256"]
    )
    cube = path.parent / "cube.npy"
    np.save(cube, np.zeros_like(np.load(cube)))
    raw = json.loads(path.read_bytes())
    raw["artifacts"][0]["sha256"] = hashlib.sha256(cube.read_bytes()).hexdigest()
    path.write_text(json.dumps(raw))
    failed = finish(mgr, client.post(url, json=args).json())
    assert (
        failed["status"] == "FAILED"
        and failed["telemetry"]["failed_stage"] == "interferometry_and_unwrap"
    )
    assert "test-only" not in mgr.registry_path.read_text() and str(ROOT) not in failed["failure"]


def test_no_success_without_outputs_and_dry_only(case, monkeypatch):
    from dhara_drishti.api.jobs import JobUnauthorizedError

    mgr, _, args = case
    monkeypatch.setenv("DHARA_DRY_RUN_ONLY", "1")
    assert not mgr.preflight_job(**args)["ready"]
    with pytest.raises(JobUnauthorizedError):
        mgr.submit_job(**args)
    monkeypatch.delenv("DHARA_DRY_RUN_ONLY")
    # A zero exit without evidence is a negative control, never execution proof.
    mgr._spawn_fn = lambda cmd, folder: psutil.Popen([sys.executable, "-c", "pass"])
    job = finish(mgr, mgr.submit_job(**args))
    assert job["exit_code"] == 0 and job["status"] == "FAILED"
    assert "result" not in job


def test_kolkata_receipt_is_not_an_offline_stack(case):
    from scripts.check_prod06_crop import RECEIPT, verified_epochs

    assert len(verified_epochs()) == 3
    mgr, path, args = case
    path.write_bytes(RECEIPT.read_bytes())
    request = dict(args, city_id="kolkata", experiment_id="baseline_b0")
    result = mgr.preflight_job(**request)
    assert not result["ready"] and "crop receipt" in result["errors"][0]
    assert result["input_sha256"] is None
    with pytest.raises(JobConflictError):
        mgr.submit_job(**request)
    assert mgr.list_jobs() == []


def test_offline_crop_integrity_synthetic(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    from scripts.check_prod06_crop import check_files

    epochs = []
    for i in range(3):
        p = tmp_path / f"synthetic{i}.tif"
        with rasterio.open(
            p,
            "w",
            driver="GTiff",
            width=128,
            height=128,
            count=1,
            dtype="complex64",
            transform=rasterio.transform.from_origin(100, 100, 1, 1),
        ) as ds:
            a = np.ones((128, 128), dtype=np.complex64) * (1 + i * 1j)
            a[i, :] = 0
            ds.write(a, 1)
        epochs.append(
            dict(
                filename=p.name,
                size_bytes=p.stat().st_size,
                sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
            )
        )
    assert check_files(tmp_path, epochs) == 125 * 128
    from scripts.check_prod06_crop import verify_stack

    chips = tmp_path / "chips"
    chips.mkdir()
    registered = []
    for i, row in enumerate(epochs):
        stamp = f"2000010{i + 1}"
        record = dict(epoch_id=stamp, acquisition_date=f"2000-01-0{i + 1}", perp_baseline_m=i)
        row.update(record)
        registered.append(record)
        folder = tmp_path / "tops_stack/merged/SLC" / stamp
        folder.mkdir(parents=True)
        shutil.copyfile(tmp_path / row["filename"], chips / row["filename"])
        full = folder / f"{stamp}.slc.full"
        shutil.copyfile(chips / row["filename"], full)
    manifest = dict(
        city_id="kolkata", mode="staged_coreg", coreg_dir="tops_stack", epochs=registered
    )
    verify_stack(tmp_path, manifest, epochs)
    with pytest.raises(ValueError, match="approved crop"):
        verify_stack(tmp_path, dict(manifest, epochs=registered[::-1]), epochs)
    shutil.copyfile(chips / epochs[0]["filename"], full)
    with pytest.raises(ValueError, match="disagrees"):
        verify_stack(tmp_path, manifest, epochs)
    p.write_bytes(bytes(p.stat().st_size))
    with pytest.raises(ValueError, match="integrity"):
        check_files(tmp_path, epochs)


def test_staged_missing_geometry_rejected_before_execution(case):
    from dhara_drishti.acquisition.coreg_registry import build_staged_coreg_manifest
    from dhara_drishti.config.loader import load_city_config
    from scripts.check_prod06_crop import RECEIPT

    mgr, path, args = case
    # Structurally incomplete synthetic handoff with valid file hashes.
    stack = path.parent / "stack"
    stack.mkdir()
    (stack / "dummy.tif").write_bytes(b"no radar geometry")
    build_staged_coreg_manifest(
        load_city_config(ROOT / "configs/cities/kolkata.yaml"),
        stack,
        path,
        coreg_manifest=RECEIPT,
    )
    request = dict(args, city_id="kolkata", experiment_id="baseline_b0")
    preflight = mgr.preflight_job(**request)
    assert not preflight["ready"] and "geometry and XML" in preflight["errors"][0]
    assert str(stack) not in json.dumps(preflight)
    with pytest.raises(JobConflictError):
        mgr.submit_job(**request)
    assert mgr.list_jobs() == []
