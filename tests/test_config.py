from dataclasses import replace

import pytest

from dhara_drishti.config import ConfigValidationError, compute_config_hash, load_run_config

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
