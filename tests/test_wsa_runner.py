import json
import sys
from dataclasses import replace
from datetime import date
from hashlib import sha256
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

from dhara_drishti.config import CityConfig, PipelineConfig, RunConfig
from dhara_drishti.orchestrator.runner import run_single_experiment


@pytest.fixture
def run_config(tmp_path):
    cube = tmp_path / "cube.npy"
    # Explicitly synthetic SLC for boundary and runner tests.
    np.save(cube, np.ones((3, 6, 6), dtype=np.complex64))
    epochs = [
        {"epoch_id": f"e{i}", "acquisition_date": f"2020-01-{day:02}", "perp_baseline_m": i}
        for i, day in enumerate((1, 13, 25))
    ]
    inputs = tmp_path / "inputs.json"
    inputs.write_text(
        json.dumps(
            {
                "mode": "synthetic",
                "product_type": "SYNTHETIC_SLC",
                "city_id": "fixture",
                "relative_orbit": 1,
                "direction": "ascending",
                "crs_epsg": 32643,
                "transform": [25, 0, 500000, 0, -25, 3200000],
                "epochs": epochs,
                "slc_cube_path": cube.name,
                "artifacts": [{"path": cube.name, "sha256": sha256(cube.read_bytes()).hexdigest()}],
            }
        )
    )
    city = CityConfig(
        "fixture",
        (76, 28, 78, 29),
        32643,
        1,
        "ascending",
        date(2020, 1, 1),
        date(2020, 1, 25),
        reference_rc=(0, 0),
    )
    return RunConfig(
        city, PipelineConfig("poisson_dct_synthetic", 24, 100), inputs, tmp_path / "out"
    )


def test_runner_reuses_stage_contract_and_isolates_runs(run_config, monkeypatch):
    calls = []

    def build_network(epochs, pipeline):
        assert len(epochs) == 3
        calls.append("network")
        return object()

    def unwrap(stack, network, config, work_dir, ledger):
        assert stack.slc_cube.shape == (3, 6, 6)
        calls.append("unwrap")
        return object()

    def deform(unwrapped, config, work_dir, ledger):
        calls.append("deform")
        work_dir.mkdir()
        product = work_dir / "products.json"
        product.write_text("{}")
        return SimpleNamespace(artifact_paths={"summary_json": product})

    for module, function, implementation in (
        ("interferometry.network", "build_pair_network", build_network),
        ("interferometry.unwrap", "run_interferometry_and_unwrap", unwrap),
        ("deformation.velocity", "estimate_deformation", deform),
    ):
        full_name = f"dhara_drishti.{module}"
        stub = ModuleType(full_name)
        setattr(stub, function, implementation)
        monkeypatch.setitem(sys.modules, full_name, stub)

    baseline = run_single_experiment(run_config)
    candidate = run_single_experiment(
        replace(run_config, experiment_id="EXP-001"), force_cold_cache=True
    )
    assert calls == ["network", "unwrap", "deform"] * 2
    assert baseline.status == candidate.status == "COMPLETED"
    assert baseline.cache_state == candidate.cache_state == "cold"
    assert baseline.run_summary_path != candidate.run_summary_path
    assert baseline.held_constant == candidate.held_constant
    assert json.loads(candidate.run_summary_path.read_text())["force_cold_cache"]


def test_checksum_failure_persists_partial_result(run_config):
    run_config.input_manifest.with_name("cube.npy").write_bytes(b"changed")
    result = run_single_experiment(run_config)
    assert result.status == "FAILED"
    assert result.failed_stage == "verify_inputs"
    assert "SHA-256 mismatch" in result.error_message
    assert result.deformation_manifest is None
    assert result.run_summary_path.exists()


def test_invalid_synthetic_reference_fails_preprocessing(run_config):
    invalid = replace(run_config, city=replace(run_config.city, reference_rc=(6, 0)))
    result = run_single_experiment(invalid)
    assert result.failed_stage == "prepare_and_coregister"
    assert "outside" in result.error_message


def test_grd_rejected_before_workspace_creation(run_config):
    manifest = json.loads(run_config.input_manifest.read_text())
    manifest["product_type"] = "GRD"
    run_config.input_manifest.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="pre-coregistered SLC"):
        run_single_experiment(run_config)
    assert not run_config.output_dir.exists()


@pytest.mark.parametrize("case", ["verified", "force_cold", "undeclared", "corrupt"])
def test_prestaged_coreg_cache_label_requires_verified_inventory(run_config, monkeypatch, case):
    cache = run_config.input_manifest.parent / "coreg"
    cache.mkdir()
    slc = cache / "fixture.slc"
    slc.write_bytes(b"synthetic cache fixture")
    manifest = json.loads(run_config.input_manifest.read_text())
    manifest.pop("slc_cube_path")
    manifest.update(
        mode="staged_coreg",
        product_type="SLC",
        coreg_dir=cache.name,
        artifacts=[
            {"path": "coreg/fixture.slc", "sha256": sha256(slc.read_bytes()).hexdigest()},
        ],
    )
    run_config.input_manifest.write_text(json.dumps(manifest))
    if case == "undeclared":
        (cache / "extra.slc").write_bytes(b"undeclared fixture")
    if case == "corrupt":
        slc.write_bytes(b"changed")
    monkeypatch.setattr(
        "dhara_drishti.orchestrator.runner.prepare_and_coregister",
        lambda *args: (_ for _ in ()).throw(RuntimeError("processing boundary fixture")),
    )
    result = run_single_experiment(run_config, force_cold_cache=(case == "force_cold"))
    summary = json.loads(result.run_summary_path.read_text())
    if case == "verified":
        assert summary["cache_state"] == "warm_coreg"
        assert summary["verified_coreg_source"] == str(cache)
        assert result.failed_stage == "prepare_and_coregister"
    else:
        assert summary["cache_state"] == "cold"
        assert summary["verified_coreg_source"] is None
        assert result.failed_stage == "verify_inputs"


def test_coregister_accepts_python_package_unwrapper_when_cli_missing(run_config, monkeypatch):
    from importlib.machinery import ModuleSpec

    from dhara_drishti.preprocessing import coregister

    cache = run_config.input_manifest.parent / "coreg"
    cache.mkdir()
    slc = cache / "fixture.slc"
    slc.write_bytes(b"synthetic cache fixture")
    manifest = json.loads(run_config.input_manifest.read_text())
    manifest.pop("slc_cube_path")
    manifest.update(
        mode="staged_coreg",
        product_type="SLC",
        coreg_dir=cache.name,
        artifacts=[{"path": "coreg/fixture.slc", "sha256": sha256(slc.read_bytes()).hexdigest()}],
    )
    run_config.input_manifest.write_text(json.dumps(manifest))
    monkeypatch.setattr(coregister.shutil, "which", lambda name: None)
    monkeypatch.setattr(
        coregister.importlib.util,
        "find_spec",
        lambda name: ModuleSpec(name, None) if name == "tophu" else None,
    )
    tophu_cfg = replace(run_config, pipeline=replace(run_config.pipeline, unwrapper="tophu"))
    inputs = coregister.prepare_and_coregister.__globals__["InputManifest"]
    from dhara_drishti.acquisition.manifest import load_input_manifest

    loaded = load_input_manifest(tophu_cfg.input_manifest, tophu_cfg.city)
    assert isinstance(loaded, inputs)
    stack = coregister.prepare_and_coregister(loaded, tophu_cfg, cache, SimpleNamespace())
    assert stack.coreg_dir == cache.resolve()
