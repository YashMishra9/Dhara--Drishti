"""Deterministic command-boundary tests for real-data adapters."""

import json
import subprocess
import sys
from datetime import date
from hashlib import sha256
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from dhara_drishti.acquisition import burst_staging as staging
from dhara_drishti.config import CityConfig, PipelineConfig, RunConfig
from dhara_drishti.orchestrator import runner
from dhara_drishti.preprocessing import tops_stack


@pytest.fixture
def raw_plan(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("sar")

    def artifact(name):
        path = tmp_path / name
        path.write_bytes(b"test fixture")
        return {"path": name, "sha256": sha256(path.read_bytes()).hexdigest()}

    city = CityConfig(
        "fixture", (76, 28, 78, 29), 32643, 1, "ascending", date(2020, 1, 1), date(2020, 2, 1)
    )
    groups = [
        [f"S1_{burst}_IW1_202001{day:02}T000000_VV_ABCD-BURST" for burst in (1, 2)]
        for day in (1, 13, 25)
    ]
    raw = {
        "mode": "asf_tops_stack",
        "burst_groups": groups,
        "min_free_bytes": 1,
        "dem": artifact("dem.wgs84"),
        "dem_sidecars": [artifact("dem.wgs84.xml"), artifact("dem.wgs84.vrt")],
        "orbits": [artifact("orbit.EOF")],
        "aux": [artifact("aux.zip")],
    }
    manifest = tmp_path / "inputs.json"
    manifest.write_text(json.dumps(raw))
    config = RunConfig(city, PipelineConfig("snaphu", 24, 100), manifest, tmp_path / "outputs")
    return raw, config


@pytest.mark.parametrize("replacement", ["GRD", "S1_9_IW1_20200101T000000_VV_ABCD-BURST"])
def test_rejects_non_burst_or_noncontiguous_groups(raw_plan, replacement):
    raw, config = raw_plan
    raw["burst_groups"][0][1] = replacement
    with pytest.raises(ValueError):
        staging.load_burst_plan(raw, config.input_manifest, config.city)


def test_nesd_preflight_requires_isce_looks_before_creating_outputs(raw_plan, monkeypatch):
    raw, config = raw_plan
    plan = staging.load_burst_plan(raw, config.input_manifest, config.city)
    monkeypatch.setattr(
        tops_stack.shutil, "which", lambda name: None if name == "looks.py" else name
    )
    work = config.output_dir / "tops"
    with pytest.raises(RuntimeError, match="NESD requires looks.py"):
        tops_stack.run_tops_stack(plan, config.city, config.output_dir / "safe", work)
    assert not work.exists()


def test_burst_retries_http_5xx_but_not_auth(tmp_path, monkeypatch):
    seen = []
    statuses = iter(
        [
            (1, "503 Server Error"),
            (
                1,
                "aiohttp.client_exceptions.ClientResponseError: 401, url=fixture?code=private-marker",
            ),
        ]
    )

    def popen(args, **kwargs):
        seen.append(args)
        status, error = next(statuses)
        return PopenFixture(status, error)

    monkeypatch.setattr(staging.subprocess, "Popen", popen)
    monkeypatch.setattr(staging.time, "sleep", lambda delay: None)
    with pytest.raises(RuntimeError, match="HTTP 401.*Earthdata") as error:
        staging.repackage("burst2safe", ("fixture",), tmp_path)
    assert len(seen) == 2
    assert "private-marker" not in str(error.value)


class PopenFixture:
    def __init__(self, returncode, error=""):
        self.returncode = returncode
        self.error = error

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def communicate(self, timeout=None):
        return None, self.error


@pytest.mark.parametrize("remote", [False, True])
def test_b0_real_adapter_chain_with_mocked_external_tools(raw_plan, monkeypatch, remote):
    raw, config = raw_plan
    if remote:
        from io import BytesIO

        from dhara_drishti.acquisition import aux_data

        class Response(BytesIO):
            def geturl(self):
                return "https://example.org/orbit.EOF"

        source = raw["orbits"][0]
        raw["orbits"] = [
            {
                "url": "https://example.org/orbit.EOF",
                "filename": source["path"],
                "sha256": source["sha256"],
            }
        ]
        config.input_manifest.write_text(json.dumps(raw))
        monkeypatch.setattr(aux_data, "urlopen", lambda *args, **kwargs: Response(b"test fixture"))
    monkeypatch.setenv("EARTHDATA_USERNAME", "fixture")
    monkeypatch.setenv("EARTHDATA_PASSWORD", "fixture")
    monkeypatch.setattr(runner, "os", SimpleNamespace(name="posix"))
    monkeypatch.setattr(staging.shutil, "which", lambda name: name)
    monkeypatch.setattr(
        staging,
        "query_sar_inventory",
        lambda city: SimpleNamespace(
            catalog={
                "features": [
                    {"properties": {"sceneName": value}}
                    for group in raw["burst_groups"]
                    for value in group
                ]
            },
            gaps=(),
            nominal_days=12,
        ),
    )

    def create_file(path, content="fake tool output"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def burst_command(args, **kwargs):
        root = Path(args[-1]) / "fixture.SAFE"
        assert args[0] == "burst2safe"
        create_file(root / "manifest.safe", "<manifest/>")
        measurement = root / "measurement" / "test.tiff"
        measurement.parent.mkdir(parents=True)
        measurement.write_bytes(b"II*\x00fixture")
        create_file(root / "annotation" / "test.xml", "<annotation/>")
        return PopenFixture(0)

    monkeypatch.setattr(
        staging,
        "subprocess",
        SimpleNamespace(Popen=burst_command, DEVNULL=subprocess.DEVNULL, PIPE=subprocess.PIPE),
    )
    monkeypatch.setattr(tops_stack, "safe_shell_path", lambda path: True)

    def tops_command(args, cwd, **kwargs):
        if args[0] == "stackSentinel.py":
            assert args[args.index("-W") + 1] == "slc"
            assert args[args.index("-C") + 1] == "NESD"
            create_file(cwd / "run_files" / "run_01")
        else:
            assert args[:2] == ["bash", "-e"]
            for stamp in ("20200101", "20200113", "20200125"):
                name = cwd / "merged" / "SLC" / stamp / f"{stamp}.slc.full"
                create_file(name)
                create_file(Path(str(name) + ".xml"))
                if stamp != "20200101":
                    pair = f"20200101_{stamp}"
                    create_file(cwd / "baselines" / pair / f"{pair}.txt", "Bperp (average): 10")
                    for axis in ("azimuth", "range"):
                        create_file(cwd / "misreg" / axis / "dates" / f"{stamp}.txt", "0.1")
            for name in ("lat", "lon", "hgt", "los"):
                for suffix in (".rdr.full", ".rdr.full.xml"):
                    create_file(cwd / "merged" / "geom_reference" / (name + suffix))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(
        tops_stack, "subprocess", SimpleNamespace(run=tops_command, STDOUT=subprocess.STDOUT)
    )

    def unwrap(stack, network, config, work_dir, ledger):
        assert stack.transform is None and stack.crs_epsg is None
        assert [epoch.perp_baseline_m for epoch in stack.epochs] == [0, 10, 10]
        return stack

    def invert(unwrapped, config, work_dir, ledger):
        product = work_dir / "mock_los_product.json"
        create_file(product)
        return SimpleNamespace(
            artifact_paths={"mock_product": product},
            geometry="LOS",
            units="mm/yr",
            crs_epsg=config.city.utm_epsg,
            transform=(25, 0, 500000, 0, -25, 3200000),
        )

    for name, symbol, function in (
        ("interferometry.network", "build_pair_network", lambda epochs, pipeline: tuple(epochs)),
        ("interferometry.unwrap", "run_interferometry_and_unwrap", unwrap),
        ("deformation.velocity", "estimate_deformation", invert),
    ):
        name = "dhara_drishti." + name
        module = ModuleType(name)
        setattr(module, symbol, function)
        monkeypatch.setitem(sys.modules, name, module)

    result = runner.run_single_experiment(config)
    assert result.status == "COMPLETED", result.error_message
    assert result.cost_ledger.download_time_sec is None
    assert result.cost_ledger.combined_staging_sec > 0
    assert not result.cost_ledger.transfer_repackaging_separated
    assert result.cost_ledger.raw_download_gb is None
    assert result.cost_ledger.compute_wall_sec > 0
    manifest_path = result.work_dir / "safe" / "acquisition_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    assert manifest["relative_orbit"] == config.city.relative_orbit
    if remote:
        assert manifest["auxiliary_transfer_bytes"] == len(b"test fixture")
        assert (result.work_dir / "auxiliary_inputs" / "orbits" / "orbit.EOF").is_file()
    assert (result.work_dir / "tops_stack" / "coreg_stack_manifest.json").is_file()


def test_burst_timeout_kills_child_and_publishes_no_product(tmp_path, monkeypatch):
    class HungProcess(PopenFixture):
        killed = False

        def communicate(self, timeout=None):
            if not self.killed:
                raise subprocess.TimeoutExpired("fixture", timeout)
            return None, "private-marker"

        def kill(self):
            self.killed = True

    process = HungProcess(1)
    monkeypatch.setattr(staging.subprocess, "Popen", lambda *args, **kwargs: process)
    with pytest.raises(RuntimeError, match="timed out") as error:
        staging.repackage("burst2safe", ("fixture",), tmp_path, timeout=1)
    assert process.killed
    assert "private-marker" not in str(error.value)
    assert not list(tmp_path.iterdir())


def test_burst_retries_transient_empty_status_then_succeeds(tmp_path, monkeypatch):
    seen = []

    def popen(args, **kwargs):
        seen.append(args)
        if len(seen) < 2:
            return PopenFixture(1, "TimeoutError: mid-stream drop")
        root = Path(args[-1]) / "fixture.SAFE"
        (root / "measurement").mkdir(parents=True)
        (root / "annotation").mkdir(parents=True)
        (root / "manifest.safe").write_text("<manifest/>")
        (root / "annotation" / "test.xml").write_text("<annotation/>")
        (root / "measurement" / "test.tiff").write_bytes(b"II*\x00fixture")
        return PopenFixture(0)

    monkeypatch.setattr(staging.subprocess, "Popen", popen)
    monkeypatch.setattr(staging.time, "sleep", lambda _: None)
    safe = staging.repackage("burst2safe", ("fixture",), tmp_path)
    assert len(seen) == 2
    assert safe.is_dir()


def test_runner_preflight_uses_short_hash_python_unwrapper_and_staged_safe_dir(
    raw_plan, tmp_path, monkeypatch
):
    from importlib.machinery import ModuleSpec

    from dhara_drishti.preprocessing import coregister

    raw, config = raw_plan
    prestaged = tmp_path / "prestaged_safe"
    prestaged.mkdir()
    raw["staged_safe_dir"] = str(prestaged)
    config.input_manifest.write_text(json.dumps(raw))
    tophu_cfg = replace_unwrapper(config, "tophu")

    monkeypatch.setattr(runner, "os", SimpleNamespace(name="posix"))
    monkeypatch.delenv("EARTHDATA_USERNAME", raising=False)
    monkeypatch.delenv("EARTHDATA_PASSWORD", raising=False)
    monkeypatch.setattr(runner, "earthdata_configured", lambda: False)
    monkeypatch.setattr(runner.shutil, "which", lambda name: None if name == "tophu" else name)
    monkeypatch.setattr(
        coregister.importlib.util,
        "find_spec",
        lambda name: ModuleSpec(name, None) if name == "tophu" else None,
    )
    seen_roots = []
    monkeypatch.setattr(
        runner,
        "stage_bursts",
        lambda plan, city, root, ledger: (
            seen_roots.append(root) or (_ for _ in ()).throw(RuntimeError("stop after staging"))
        ),
    )

    result = runner.run_single_experiment(tophu_cfg)
    assert seen_roots == [prestaged.resolve()]
    assert len(result.work_dir.parent.name) == 12
    assert result.failed_stage == "stage_asf_bursts"
    assert "stop after staging" in result.error_message


def replace_unwrapper(config: RunConfig, unwrapper: str) -> RunConfig:
    from dataclasses import replace

    return replace(config, pipeline=replace(config.pipeline, unwrapper=unwrapper))
