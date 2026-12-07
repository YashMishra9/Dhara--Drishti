"""Unit tests for MOD-07 sweep layer (src/dhara_drishti/orchestrator/sweep.py)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict
import pytest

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


def test_run_budget_sweep_requires_wsa_runner_when_not_injected() -> None:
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
