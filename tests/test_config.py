import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from dhara_drishti.config import (
    ConfigValidationError,
    compute_config_hash,
    load_run_config,
    load_sweep_config,
)
from dhara_drishti.config.loader import load_city_config

CITY = """
city_id: synthetic
aoi_bounds: [76, 28, 78, 29]
utm_epsg: 32643
relative_orbit: 1
direction: ascending
start_date: 2020-01-01
end_date: 2020-03-01
reference_rc: [0, 0]
"""
RUN = """
input_manifest: inputs.json
pipeline:
  unwrapper: poisson_dct_synthetic
  max_temporal_days: 24
  max_perp_baseline_m: 100
"""


def test_config_load_and_hash(tmp_path):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY)
    run.write_text(RUN)
    config = load_run_config(city, run)
    assert config.input_manifest == tmp_path / "inputs.json"
    assert config.city.reference_rc == (0, 0)
    assert config.config_hash == compute_config_hash(replace(config, experiment_id="EXP-1"))
    modified = load_run_config(city, run, overrides={"multilook_looks": [2, 2]})
    assert compute_config_hash(modified) != config.config_hash
    overridden = load_run_config(city, run, input_manifest=tmp_path / "staged.json")
    assert overridden.input_manifest == tmp_path / "staged.json"
    assert overridden.config_hash != config.config_hash


def test_config_rejects_duplicate_nested_keys(tmp_path):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY)
    run.write_text(RUN + "  max_temporal_days: 48\n")
    with pytest.raises(ConfigValidationError, match="Duplicate configuration key"):
        load_run_config(city, run)


@pytest.mark.parametrize(
    "city, track, direction", [("ahmedabad", 34, "descending"), ("kolkata", 12, "ascending")]
)
def test_ph02_catalog_config_candidates(city, track, direction):
    path = Path(__file__).resolve().parents[1] / "configs" / "proposals" / city / "city.yaml"
    config = load_city_config(path)
    assert (config.city_id, config.relative_orbit, config.direction) == (city, track, direction)
    assert config.reference_latlon is None


@pytest.mark.parametrize(
    "updates",
    [
        {"vertical": True},
        {"multilook_looks": [True, 1]},
        {"pre_unwrap_coherence_min": 1.1},
        {"max_temporal_days": 0},
    ],
)
def test_invalid_pipeline_settings(tmp_path, updates):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY)
    run.write_text(RUN)
    with pytest.raises(ConfigValidationError):
        load_run_config(city, run, overrides=updates)


def test_reversed_aoi(tmp_path):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY.replace("[76, 28, 78, 29]", "[78, 28, 76, 29]"))
    run.write_text(RUN)
    with pytest.raises(ConfigValidationError, match="AOI"):
        load_run_config(city, run)


def test_json_yaml_hash_equivalence_and_deterministic_order(tmp_path):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY)
    run.write_text(RUN)
    expected = load_run_config(city, run)
    city_json, run_json = tmp_path / "city.json", tmp_path / "run.json"
    city_json.write_text(json.dumps(yaml.safe_load(CITY), default=str, sort_keys=True))
    run_json.write_text(json.dumps(yaml.safe_load(RUN), sort_keys=True))
    assert load_run_config(city_json, run_json) == expected


@pytest.mark.parametrize(
    "change",
    [
        "aoi_bounds: [false, 28, 78, 29]",
        "reference_latlon: [29.1, 77]",
        "start_date: invalid",
        "utm_epsg: 4326",
        "relative_orbit: 0",
        "direction: both",
    ],
)
def test_city_boundary_errors(tmp_path, change):
    key = change.split(":")[0]
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(
        "\n".join(line for line in CITY.splitlines() if not line.startswith(f"{key}:"))
        + "\n"
        + change
    )
    run.write_text(RUN)
    with pytest.raises(ConfigValidationError):
        load_run_config(city, run)


def test_sweep_config_preserves_runner_contract(tmp_path):
    path = tmp_path / "sweep.json"
    path.write_text(
        json.dumps(
            {
                "levers": {"multilook_looks": [[2, 2], [4, 2]], "redundant_k": [2, 4]},
                "mode": "cartesian",
                "halt_on_error": True,
                "experiment_prefix": "D3",
            }
        )
    )
    config = load_sweep_config(path)
    assert config.mode == "cartesian"
    assert config.halt_on_error is True
    assert config.experiment_prefix == "D3"
    grid = config.levers
    assert grid == {"multilook_looks": ((2, 2), (4, 2)), "redundant_k": (2, 4)}
    grid.clear()
    assert config.levers


@pytest.mark.parametrize(
    "data",
    [
        {"levers": {"city_id": ["another"]}},
        {"levers": {"max_temporal_days": [1.5]}},
        {"levers": {"network_strategy": ["wrong"]}},
        {"levers": {"max_perp_baseline_m": [0]}},
        {"levers": {"pre_unwrap_coherence_min": [1]}},
        {"levers": {"multilook_looks": [[2, 2], [2, 2]]}},
        {"levers": {"redundant_k": []}},
        {"levers": {"redundant_k": [2]}, "halt_on_error": "false"},
    ],
)
def test_rejects_invalid_sweep_config(tmp_path, data):
    path = tmp_path / "sweep.yaml"
    path.write_text(yaml.safe_dump(data))
    with pytest.raises(ConfigValidationError):
        load_sweep_config(path)


def test_pipeline_cli_applies_override_before_running(tmp_path):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY)
    run.write_text(RUN)
    script = Path(__file__).resolve().parents[1] / "scripts" / "run_pipeline.py"
    result = subprocess.run(
        [sys.executable, str(script), str(city), str(run), "--set", "multilook_looks=[0, 2]"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "multilook_looks must be a positive integer" in result.stderr
    assert "inputs.json" not in result.stderr


def test_malformed_yaml_fails_preflight(tmp_path):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY)
    run.write_text("pipeline: [")
    with pytest.raises(ConfigValidationError, match="run.yaml"):
        load_run_config(city, run)


def test_blank_manifest_path_is_rejected_before_resolution(tmp_path):
    city, run = tmp_path / "city.yaml", tmp_path / "run.yaml"
    city.write_text(CITY)
    run.write_text(RUN.replace("inputs.json", "''"))
    with pytest.raises(ConfigValidationError, match="input_manifest"):
        load_run_config(city, run)


def test_approved_delhi_city_and_baseline_b0_configs_load_cleanly():
    repo = Path(__file__).resolve().parents[1]
    config = load_run_config(
        repo / "configs" / "cities" / "delhi_ncr.yaml",
        repo / "configs" / "experiments" / "baseline_b0.yaml",
    )
    assert config.city.city_id == "delhi_ncr"
    assert config.city.reference_latlon == pytest.approx((28.61864281, 77.03276062))
    assert config.experiment_id == "B0"
    assert config.pipeline.network_strategy == "dense_sbas"
    assert config.pipeline.unwrapper == "snaphu"
    assert config.input_manifest.is_file()
    if repo.as_posix() == "/mnt/d/Dhara--Drishti":
        assert (
            config.config_hash
            == "22c362e2e9ebe4c21862fbe077f001bb31e54eb736a0402052645ba3f001c0ef"
        )
    explicit_default = load_run_config(
        repo / "configs" / "cities" / "delhi_ncr.yaml",
        repo / "configs" / "experiments" / "baseline_b0.yaml",
        overrides={"goldstein_alpha": 0.0},
    )
    assert explicit_default.config_hash == config.config_hash


def test_tophu_callback_and_goldstein_alpha_config_validation():
    repo = Path(__file__).resolve().parents[1]
    d3_009 = load_run_config(
        repo / "configs" / "cities" / "delhi_ncr.yaml",
        repo / "configs" / "experiments" / "d3_009_tophu_icu.yaml",
    )
    assert d3_009.experiment_id == "D3-009"
    assert d3_009.pipeline.unwrapper == "tophu"
    assert d3_009.pipeline.tophu_callback == "icu"
    assert d3_009.pipeline.goldstein_alpha == 0.5
    with pytest.raises(ConfigValidationError, match="tophu_callback requires"):
        load_run_config(
            repo / "configs" / "cities" / "delhi_ncr.yaml",
            repo / "configs" / "experiments" / "baseline_b0.yaml",
            overrides={"tophu_callback": "icu"},
        )
    with pytest.raises(ConfigValidationError, match="goldstein_alpha"):
        load_run_config(
            repo / "configs" / "cities" / "delhi_ncr.yaml",
            repo / "configs" / "experiments" / "d3_009_tophu_icu.yaml",
            overrides={"goldstein_alpha": 1.2},
        )
