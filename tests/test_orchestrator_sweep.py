"""Unit tests for MOD-07 sweep layer (src/dhara_drishti/orchestrator/sweep.py)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from dhara_drishti.orchestrator.sweep import (
    OrchestratorDependencyError,
    SweepValidationError,
    build_sweep_configs,
    run_budget_sweep,
    write_sweep_manifest,
)


class _PipelinePydantic(BaseModel):
    model_config = ConfigDict(frozen=True)
    network_strategy: str = "dense_sbas"
    multilook_looks: tuple[int, int] = (20, 4)
    pre_unwrap_coherence_min: float = 0.25
    crop_mode: str = "urban_burst_aoi"
    scatterer_mode: str = "ps_ds"


class _CityPydantic(BaseModel):
    model_config = ConfigDict(frozen=True)
    city_id: str = "delhi_ncr"
    utm_epsg: int = 32643


class _RunConfigPydantic(BaseModel):
    model_config = ConfigDict(frozen=True)
    run_id: str = "delhi_ncr_B0"
    experiment_id: str = "B0"
    config_hash: str = "basehash"
    city: _CityPydantic = _CityPydantic()
    pipeline: _PipelinePydantic = _PipelinePydantic()


@dataclass(frozen=True)
class _FakeResult:
    run_id: str
    experiment_id: str
    config_hash: str
    status: str
    cache_state: str
    work_dir: Path


def test_build_sweep_configs_one_at_a_time_preserves_base_immutability() -> None:
    base = _RunConfigPydantic()
    sweep_spec = {
        "mode": "one_at_a_time",
        "levers": {
            "multilook_looks": [(40, 8), (80, 16)],
            "pre_unwrap_coherence_min": [0.4, 0.55],
        },
    }
    configs = build_sweep_configs(base, sweep_spec)
    assert len(configs) == 4
    # Sorted lever names: multilook_looks first, pre_unwrap_coherence_min second.
    assert configs[0].pipeline.multilook_looks == (40, 8)
    assert configs[0].pipeline.pre_unwrap_coherence_min == 0.25  # untouched
    assert configs[2].pipeline.multilook_looks == (20, 4)         # untouched
    assert configs[2].pipeline.pre_unwrap_coherence_min == 0.4
    assert [c.experiment_id for c in configs] == ["EXP-001", "EXP-002", "EXP-003", "EXP-004"]
    assert len({c.config_hash for c in configs}) == 4
    # Base config untouched.
    assert base.experiment_id == "B0"
    assert base.pipeline.multilook_looks == (20, 4)


def test_build_sweep_configs_cartesian_and_validation_errors() -> None:
    base = _RunConfigPydantic()
    cartesian = build_sweep_configs(
        base,
        {
            "mode": "cartesian",
            "levers": {
                "network_strategy": ["redundant_k", "sparse_long_baseline"],
                "scatterer_mode": ["ps_ds", "ps_only"],
            },
        },
    )
    assert len(cartesian) == 4

    # Attempting to vary baseline invariants (track/aoi/city/dates) must fail loudly.
    with pytest.raises(SweepValidationError, match="baseline invariant"):
        build_sweep_configs(base, {"levers": {"date_range": [("2023-01-01", "2024-01-01")]}})

    with pytest.raises(SweepValidationError, match="multilook_looks"):
        build_sweep_configs(base, {"levers": {"multilook_looks": [(0, 4)]}})

    with pytest.raises(SweepValidationError, match="pre_unwrap_coherence_min"):
        build_sweep_configs(base, {"levers": {"pre_unwrap_coherence_min": [1.0]}})

    with pytest.raises(SweepValidationError, match="Duplicate configuration hash"):
        build_sweep_configs(base, {"levers": {"pre_unwrap_coherence_min": [0.4, 0.4]}})


def test_run_budget_sweep_delegates_to_runner_and_handles_failures(tmp_path: Path) -> None:
    base = _RunConfigPydantic()
    seen_calls: list[tuple[str, str, bool]] = []

    def _mock_runner(cfg: Any, force_cold_cache: bool = False) -> _FakeResult:
        seen_calls.append((cfg.experiment_id, cfg.config_hash, force_cold_cache))
        status = "FAILED" if cfg.experiment_id == "EXP-002" else "COMPLETED"
        return _FakeResult(
            run_id=cfg.run_id,
            experiment_id=cfg.experiment_id,
            config_hash=cfg.config_hash,
            status=status,
            cache_state="cold" if force_cold_cache else "warm_coreg",
            work_dir=tmp_path / cfg.experiment_id,
        )

    sweep = {
        "mode": "one_at_a_time",
        "halt_on_error": False,
        "levers": {"pre_unwrap_coherence_min": [0.3, 0.6, 0.7]},
    }
    results = run_budget_sweep(base, sweep, force_cold_cache=True, runner=_mock_runner)
    assert [r.status for r in results] == ["COMPLETED", "FAILED", "COMPLETED"]
    assert all(cold is True for _, _, cold in seen_calls)

    # With halt_on_error=True, stop cleanly after EXP-002 FAILED while preserving diagnostics.
    seen_calls.clear()
    halted = run_budget_sweep(
        base,
        {**sweep, "halt_on_error": True},
        force_cold_cache=False,
        runner=_mock_runner,
    )
    assert [r.experiment_id for r in halted] == ["EXP-001", "EXP-002"]
    assert len(seen_calls) == 2


def test_run_budget_sweep_requires_wsa_runner_when_not_injected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "dhara_drishti.orchestrator.runner", None)
    base = _RunConfigPydantic()
    sweep = {"levers": {"pre_unwrap_coherence_min": [0.4]}}
    with pytest.raises(OrchestratorDependencyError, match="run_single_experiment"):
        run_budget_sweep(base, sweep)


def test_write_sweep_manifest_records_planned_and_executed_states(tmp_path: Path) -> None:
    import json

    base = _RunConfigPydantic()
    configs = build_sweep_configs(base, {"levers": {"scatterer_mode": ["ps_ds", "ps_only"]}})
    planned_path = write_sweep_manifest(configs, tmp_path / "planned.json")
    planned_data = json.loads(planned_path.read_text(encoding="utf-8"))
    assert planned_data["n_experiments"] == 2
    assert [e["status"] for e in planned_data["experiments"]] == ["PLANNED", "PLANNED"]

    results = run_budget_sweep(
        base,
        {"levers": {"scatterer_mode": ["ps_ds", "ps_only"]}},
        runner=lambda cfg, force_cold_cache=False: _FakeResult(
            run_id=cfg.run_id,
            experiment_id=cfg.experiment_id,
            config_hash=cfg.config_hash,
            status="COMPLETED",
            cache_state="cold",
            work_dir=tmp_path / cfg.experiment_id,
        ),
    )
    done_path = write_sweep_manifest(configs, tmp_path / "done.json", results=results)
    done_data = json.loads(done_path.read_text(encoding="utf-8"))
    assert [e["status"] for e in done_data["experiments"]] == ["COMPLETED", "COMPLETED"]


def test_wsb_outputs_integrate_with_mod08_dual_scale_evaluation(tmp_path: Path) -> None:
    """Verify MOD-05 -> MOD-06 -> MOD-07 sweep feeds directly into WS-C MOD-08 dual-scale gate."""
    from datetime import date, timedelta

    import numpy as np

    from dhara_drishti.deformation import SENTINEL1_C_BAND_WAVELENGTH_M, estimate_deformation
    from dhara_drishti.evaluation import GateConfig, evaluate_against_baseline
    from dhara_drishti.interferometry import (
        EpochMeta,
        NetworkConfig,
        build_pair_network,
        run_interferometry_and_unwrap,
    )

    t0 = date(2024, 1, 1)
    epochs = [EpochMeta(f"E{i:02d}", t0 + timedelta(days=36 * i)) for i in range(9)]
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=72))

    # Build synthetic 32x32 UTM 25m SLC stack with a -35 mm/yr subsidence bowl.
    yy, xx = np.mgrid[0:32, 0:32]
    vel_mmyr = -35.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2 * 5.0**2))
    vel_rel = vel_mmyr - vel_mmyr[0, 0]
    rng = np.random.default_rng(77)
    speckle = rng.uniform(-np.pi, np.pi, size=(32, 32))
    wavelength = SENTINEL1_C_BAND_WAVELENGTH_M

    slc_cube = np.stack(
        [
            np.exp(
                1j
                * (
                    speckle
                    - (4.0 * np.pi / wavelength) * ((vel_rel * ((ep.acquisition_date - t0).days / 365.25)) / 1000.0)
                )
            )
            for ep in epochs
        ],
        axis=0,
    )
    base_transform = (25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0)

    def _run_synthetic(cfg: Any, force_cold_cache: bool = False) -> dict[str, Any]:
        run_dir = tmp_path / cfg["experiment_id"]
        unw = run_interferometry_and_unwrap(
            stack={"slc_cube": slc_cube, "crs_epsg": 32643, "transform": base_transform},
            network=net,
            config=cfg,
            work_dir=run_dir / "mod05",
        )
        prod = estimate_deformation(unw, config=cfg, work_dir=run_dir / "mod06")
        ml = cfg["pipeline"]["multilook_looks"]
        compute_sec = 100.0 if ml == (1, 1) else 35.0
        return {
            "run_id": cfg["run_id"],
            "city_id": cfg["city"]["city_id"],
            "experiment_id": cfg["experiment_id"],
            "config_hash": cfg["config_hash"],
            "status": "COMPLETED",
            "cache_state": "cold" if force_cold_cache else "warm_coreg",
            "held_constant": {
                "track": "T071",
                "direction": "DESCENDING",
                "date_range": ["2024-01-01", "2024-10-15"],
                "reference_point_latlon": [28.55, 77.15],
            },
            "cost_ledger": {
                "download_time_sec": 12.0,
                "compute_wall_sec": compute_sec,
                "peak_rss_gb": 1.2 if ml == (1, 1) else 0.7,
                "peak_scratch_gb": 2.0,
                "retained_output_gb": 0.1,
            },
            "deformation_manifest": prod,
        }

    base_cfg = {
        "run_id": "delhi_synth_B0",
        "experiment_id": "B0",
        "config_hash": "b0hash",
        "city": {
            "city_id": "delhi_ncr_synth",
            "utm_epsg": 32643,
            "transform": base_transform,
            "reference_rc": [0, 0],
            "reference_latlon": [28.55, 77.15],
        },
        "pipeline": {
            "unwrapper": "poisson_dct_synthetic",
            "multilook_looks": (1, 1),
            "pre_unwrap_coherence_min": 0.4,
            "coherence_window": (3, 3),
            "min_temporal_coherence": 0.8,
            "wavelength_m": wavelength,
            "coherence_weights": True,
        },
    }

    b0_result = _run_synthetic(base_cfg, force_cold_cache=True)
    sweep_results = run_budget_sweep(
        base_cfg,
        {"levers": {"multilook_looks": [(2, 2)]}},
        force_cold_cache=True,
        runner=_run_synthetic,
    )
    assert len(sweep_results) == 1
    cand = sweep_results[0]
    assert cand["deformation_manifest"].crs_epsg == 32643
    assert cand["deformation_manifest"].transform == (50.0, 0.0, 700000.0, 0.0, -50.0, 3170000.0)

    gate = GateConfig(
        status="LOCKED",
        min_coverage_pct=85.0,
        max_rmse_mmyr=5.0,
        max_abs_bias_mmyr=2.0,
        min_spatial_r=0.9,
        min_hotspot_f1=0.8,
        block_spacing_m=200.0,
        hotspot_threshold_mmyr=10.0,
    )
    paired = evaluate_against_baseline(b0_result, cand, gate)
    assert paired.gate_verdict == "PASS"
    assert paired.validation_grade == "C"
    assert paired.rmse_mmyr < 5.0
    assert paired.spatial_corr_block_pearson > 0.9
    assert paired.compute_time_delta_pct < 0.0


def test_real_wsa_runner_and_sweep_config_with_mod08_gate(tmp_path: Path) -> None:
    """Exercise full unmocked WS-A (MOD-01/02/04/07 runner) -> WS-B (MOD-05/06/sweep) -> WS-C (MOD-08)."""
    import json
    from datetime import date, timedelta
    from hashlib import sha256

    import numpy as np

    from dhara_drishti.config import (
        CityConfig,
        PipelineConfig,
        RunConfig,
        SweepConfig,
        compute_config_hash,
    )
    from dhara_drishti.deformation import SENTINEL1_C_BAND_WAVELENGTH_M
    from dhara_drishti.evaluation import GateConfig, evaluate_against_baseline
    from dhara_drishti.orchestrator.runner import run_single_experiment

    t0 = date(2024, 1, 1)
    epoch_dates = [t0 + timedelta(days=36 * i) for i in range(9)]
    yy, xx = np.mgrid[0:32, 0:32]
    vel_mmyr = -35.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2 * 5.0**2))
    vel_rel = vel_mmyr - vel_mmyr[0, 0]
    speckle = np.random.default_rng(77).uniform(-np.pi, np.pi, size=(32, 32))
    wavelength = SENTINEL1_C_BAND_WAVELENGTH_M

    slc_cube = np.stack(
        [
            np.exp(
                1j
                * (
                    speckle
                    - (4.0 * np.pi / wavelength) * ((vel_rel * ((d - t0).days / 365.25)) / 1000.0)
                )
            )
            for d in epoch_dates
        ],
        axis=0,
    ).astype(np.complex64)

    cube_path = tmp_path / "slc_cube.npy"
    np.save(cube_path, slc_cube)
    inputs_path = tmp_path / "inputs.json"
    inputs_path.write_text(
        json.dumps(
            {
                "mode": "synthetic",
                "product_type": "SYNTHETIC_SLC",
                "city_id": "delhi_synth",
                "relative_orbit": 27,
                "direction": "ascending",
                "crs_epsg": 32643,
                "transform": [25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0],
                "epochs": [
                    {"epoch_id": f"E{i:02d}", "acquisition_date": d.isoformat(), "perp_baseline_m": 0.0}
                    for i, d in enumerate(epoch_dates)
                ],
                "slc_cube_path": cube_path.name,
                "artifacts": [{"path": cube_path.name, "sha256": sha256(cube_path.read_bytes()).hexdigest()}],
            }
        ),
        encoding="utf-8",
    )

    city = CityConfig(
        city_id="delhi_synth",
        aoi_bounds=(77.00, 28.48, 77.13, 28.62),
        utm_epsg=32643,
        relative_orbit=27,
        direction="ascending",
        start_date=epoch_dates[0],
        end_date=epoch_dates[-1],
        reference_latlon=(28.55, 77.10),
        reference_rc=(0, 0),
    )
    pipeline = PipelineConfig(
        unwrapper="poisson_dct_synthetic",
        max_temporal_days=72,
        max_perp_baseline_m=150.0,
        network_strategy="dense_sbas",
        multilook_looks=(1, 1),
        pre_unwrap_coherence_min=0.4,
        coherence_window=(3, 3),
    )
    base_cfg = RunConfig(city=city, pipeline=pipeline, input_manifest=inputs_path, output_dir=tmp_path / "runs")
    base_cfg = type(base_cfg)(
        city=base_cfg.city,
        pipeline=base_cfg.pipeline,
        input_manifest=base_cfg.input_manifest,
        output_dir=base_cfg.output_dir,
        experiment_id="B0",
        config_hash=compute_config_hash(base_cfg),
    )

    b0_result = run_single_experiment(base_cfg, force_cold_cache=True)
    assert b0_result.status == "COMPLETED", b0_result.error_message

    sweep_cfg = SweepConfig(levers={"multilook_looks": [(2, 2)]})
    # No runner= mock: calls real WS-A run_single_experiment end-to-end!
    sweep_results = run_budget_sweep(base_cfg, sweep_cfg, force_cold_cache=True)
    assert len(sweep_results) == 1
    exp_result = sweep_results[0]
    assert exp_result.status == "COMPLETED", exp_result.error_message
    assert exp_result.deformation_manifest is not None
    assert exp_result.deformation_manifest.crs_epsg == 32643
    assert exp_result.deformation_manifest.transform == (50.0, 0.0, 700000.0, 0.0, -50.0, 3170000.0)
    assert exp_result.cost_ledger.compute_wall_sec > 0.0

    gate = GateConfig(
        status="LOCKED",
        min_coverage_pct=85.0,
        max_rmse_mmyr=5.0,
        max_abs_bias_mmyr=2.0,
        min_spatial_r=0.9,
        min_hotspot_f1=0.8,
        block_spacing_m=200.0,
        hotspot_threshold_mmyr=10.0,
    )
    paired = evaluate_against_baseline(b0_result, exp_result, gate)
    assert paired.gate_verdict == "PASS"
    assert paired.rmse_mmyr < 5.0
