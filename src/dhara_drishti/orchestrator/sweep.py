"""Budgeted parameter-sweep orchestrator delegating to runner.py (MOD-07 / WS-B).

Expands validated D3 cost-lever matrices into isolated RunConfig instances and
executes every run exclusively through WS-A's `run_single_experiment()` contract.
Never imports or duplicates stage logic from MOD-03..MOD-06 or evaluation (MOD-08).
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import logging
from dataclasses import asdict, is_dataclass, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Protocol, runtime_checkable

LOGGER = logging.getLogger("dhara_drishti.orchestrator.sweep")

HELD_CONSTANT_INVARIANTS = frozenset(
    {
        "city_id",
        "city",
        "aoi",
        "aoi_bounds",
        "track",
        "relative_orbit",
        "direction",
        "date_range",
        "start_date",
        "end_date",
        "reference_point",
        "reference_rc",
        "reference_latlon",
        "utm_epsg",
        "crs_epsg",
    }
)

VALID_NETWORK_STRATEGIES = frozenset({"dense_sbas", "redundant_k", "sparse_long_baseline"})
VALID_CROP_MODES = frozenset({"full_frame", "urban_burst_aoi"})
VALID_SCATTERER_MODES = frozenset({"ps_ds", "ps_only"})


class SweepValidationError(ValueError):
    """Raised pre-flight when sweep lever grids, invariants, or run IDs are invalid."""


class OrchestratorDependencyError(ImportError):
    """Raised when WS-A's orchestrator/runner.py contract is not yet available."""


@runtime_checkable
class SingleExperimentRunner(Protocol):
    """Structural contract matching WS-A's `orchestrator/runner.py:run_single_experiment`."""

    def __call__(self, config: Any, force_cold_cache: bool = False) -> Any: ...


def _to_serializable(obj: Any) -> Any:
    """Convert configs cleanly into JSON-safe structures for deterministic hashing."""
    if hasattr(obj, "model_dump") and callable(obj.model_dump):
        return obj.model_dump(mode="json")
    if is_dataclass(obj) and not isinstance(obj, type):
        return _to_serializable(asdict(obj))
    if isinstance(obj, SimpleNamespace):
        return {k: _to_serializable(v) for k, v in vars(obj).items()}
    if isinstance(obj, dict):
        return {str(k): _to_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_serializable(v) for v in obj]
    return obj


def _compute_hash(config: Any) -> str:
    """Delegate hashing to MOD-01 when available; fallback to canonical SHA-256."""
    try:
        from dhara_drishti.config.loader import compute_config_hash  # type: ignore

        return str(compute_config_hash(config))
    except ImportError:
        payload = _to_serializable(config)
        # Exclude derived run/experiment IDs so identical parameter settings hash identically.
        if isinstance(payload, dict):
            payload = {
                k: v
                for k, v in payload.items()
                if k not in ("config_hash", "run_id", "experiment_id", "output_dir")
            }
        encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


def _clone_and_update(obj: Any, updates: dict[str, Any]) -> Any:
    """Immutably clone and patch a dict, dataclass, Pydantic v2 model, or SimpleNamespace."""
    if hasattr(obj, "model_copy") and callable(obj.model_copy):
        return obj.model_copy(update=updates)
    if is_dataclass(obj) and not isinstance(obj, type):
        return replace(obj, **updates)
    if isinstance(obj, dict):
        copied = copy.deepcopy(obj)
        copied.update(updates)
        return copied
    if isinstance(obj, SimpleNamespace):
        copied_ns = copy.deepcopy(obj)
        for k, v in updates.items():
            setattr(copied_ns, k, v)
        return copied_ns
    copied = copy.deepcopy(obj)
    for k, v in updates.items():
        setattr(copied, k, v)
    return copied


def _get_field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has_field(obj: Any, name: str) -> bool:
    if isinstance(obj, dict):
        return name in obj
    return hasattr(obj, name)


def _validate_lever_value(name: str, value: Any) -> None:
    """Enforce domain sanity on individual D3 lever values before execution."""
    if name in HELD_CONSTANT_INVARIANTS:
        raise SweepValidationError(
            f"Parameter {name!r} is a baseline invariant (EVALUATION_PROTOCOL Section 2.5) and "
            "cannot be varied inside a D3 lever sweep."
        )
    if name == "network_strategy" and value not in VALID_NETWORK_STRATEGIES:
        raise SweepValidationError(f"Invalid network_strategy {value!r}.")
    if name == "crop_mode" and value not in VALID_CROP_MODES:
        raise SweepValidationError(f"Invalid crop_mode {value!r}.")
    if name == "scatterer_mode" and value not in VALID_SCATTERER_MODES:
        raise SweepValidationError(f"Invalid scatterer_mode {value!r}.")
    if name == "multilook_looks":
        if (
            not isinstance(value, (tuple, list))
            or len(value) != 2
            or int(value[0]) < 1
            or int(value[1]) < 1
        ):
            raise SweepValidationError(
                f"multilook_looks must be a 2-tuple of positive integers; got {value!r}."
            )
    if name == "pre_unwrap_coherence_min":
        val_f = float(value)
        if not (0.0 <= val_f < 1.0):
            raise SweepValidationError(
                f"pre_unwrap_coherence_min must lie in [0.0, 1.0); got {value!r}."
            )
    if name in ("redundant_k", "max_temporal_days", "mini_stack_size") and int(value) < 1:
        raise SweepValidationError(f"Parameter {name!r} must be >= 1; got {value!r}.")
    if name == "max_perp_baseline_m" and float(value) <= 0.0:
        raise SweepValidationError(f"max_perp_baseline_m must be > 0; got {value!r}.")


def _apply_lever_overrides(base_config: Any, overrides: dict[str, Any], exp_id: str) -> Any:
    """Produce a fresh RunConfig copy with pipeline lever overrides and updated ID/hash."""
    updated = copy.deepcopy(base_config)
    pipeline_obj = _get_field(updated, "pipeline", None)

    if pipeline_obj is not None:
        pipeline_updates = dict(overrides)
        new_pipeline = _clone_and_update(pipeline_obj, pipeline_updates)
        root_updates: dict[str, Any] = {"pipeline": new_pipeline}
    else:
        root_updates = dict(overrides)

    if _has_field(updated, "experiment_id"):
        root_updates["experiment_id"] = exp_id
    elif isinstance(updated, dict):
        root_updates["experiment_id"] = exp_id

    city_obj = _get_field(updated, "city", None)
    city_id = _get_field(city_obj, "city_id", _get_field(updated, "city_id", "city"))
    if _has_field(updated, "run_id") and _get_field(updated, "run_id", None) is not None:
        root_updates["run_id"] = f"{city_id}_{exp_id}"

    candidate = _clone_and_update(updated, root_updates)
    cfg_hash = _compute_hash(candidate)
    if _has_field(candidate, "config_hash") or isinstance(candidate, dict):
        candidate = _clone_and_update(candidate, {"config_hash": cfg_hash})
    return candidate


def _extract_lever_grid(sweep_spec: Any) -> tuple[dict[str, list[Any]], str, str]:
    """Normalize SweepConfig fields supporting MOD-01 schemas, dataclasses, or dicts."""
    levers = _get_field(sweep_spec, "levers", _get_field(sweep_spec, "parameter_grid", None))
    if not isinstance(levers, dict) or not levers:
        raise SweepValidationError("SweepConfig must define a non-empty `levers` mapping.")

    mode = str(_get_field(sweep_spec, "mode", "one_at_a_time"))
    if mode not in ("one_at_a_time", "cartesian"):
        raise SweepValidationError(f"Unsupported sweep mode {mode!r}; expected 'one_at_a_time' or 'cartesian'.")

    prefix = str(_get_field(sweep_spec, "experiment_prefix", "EXP"))
    normalized: dict[str, list[Any]] = {}
    for key, values in levers.items():
        if not isinstance(values, (list, tuple)) or len(values) == 0:
            raise SweepValidationError(f"Lever {key!r} must map to a non-empty list of candidate values.")
        for val in values:
            _validate_lever_value(str(key), val)
        normalized[str(key)] = list(values)

    return normalized, mode, prefix


def build_sweep_configs(base_config: Any, sweep_spec: Any) -> list[Any]:
    """Expand a validated SweepConfig into isolated RunConfig variants without mutating base_config.

    Validates all lever domains, baseline invariants, and duplicate run/hash collisions
    pre-flight before any SAR stage executes.
    """
    levers, mode, prefix = _extract_lever_grid(sweep_spec)

    override_sets: list[dict[str, Any]] = []
    if mode == "one_at_a_time":
        for lever_name in sorted(levers.keys()):
            for val in levers[lever_name]:
                override_sets.append({lever_name: val})
    else:
        keys = sorted(levers.keys())
        for combo in itertools.product(*(levers[k] for k in keys)):
            override_sets.append(dict(zip(keys, combo)))

    configs: list[Any] = []
    seen_hashes: set[str] = set()
    seen_exp_ids: set[str] = set()

    for idx, overrides in enumerate(override_sets, start=1):
        exp_id = f"{prefix}-{idx:03d}"
        if exp_id in seen_exp_ids:
            raise SweepValidationError(f"Duplicate generated experiment_id {exp_id!r}.")
        seen_exp_ids.add(exp_id)

        cfg = _apply_lever_overrides(base_config, overrides, exp_id=exp_id)
        cfg_hash = _get_field(cfg, "config_hash", None) or _compute_hash(cfg)
        if cfg_hash in seen_hashes:
            raise SweepValidationError(
                f"Duplicate configuration hash {cfg_hash!r} produced by sweep parameter combination {overrides}."
            )
        seen_hashes.add(cfg_hash)
        configs.append(cfg)

    LOGGER.info(
        "Expanded budget sweep matrix",
        extra={"module_id": "MOD-07", "stage": "sweep_expand", "mode": mode, "n_runs": len(configs)},
    )
    return configs


def _resolve_runner(runner: SingleExperimentRunner | None) -> Callable[..., Any]:
    """Resolve WS-A's `run_single_experiment()` contract or fail loudly with actionable context."""
    if runner is not None:
        return runner
    try:
        from dhara_drishti.orchestrator.runner import run_single_experiment  # type: ignore

        return run_single_experiment
    except ImportError as exc:
        raise OrchestratorDependencyError(
            "WS-A's `dhara_drishti.orchestrator.runner.run_single_experiment` is not yet present "
            "or failed to import. Merge WS-A runner.py or pass an explicit runner callable in tests."
        ) from exc


def run_budget_sweep(
    base_config: Any,
    sweep_spec: Any,
    force_cold_cache: bool = False,
    *,
    runner: SingleExperimentRunner | None = None,
) -> list[Any]:
    """Execute a D3 budget sweep strictly through WS-A's `run_single_experiment()` contract.

    Never duplicates MOD-03..MOD-06 orchestration logic. Preserves partial diagnostics
    when an individual experiment returns `status='FAILED'` and honors `halt_on_error`.
    """
    execute_single = _resolve_runner(runner)
    configs = build_sweep_configs(base_config, sweep_spec)
    halt_on_error = bool(_get_field(sweep_spec, "halt_on_error", False))

    results: list[Any] = []
    for cfg in configs:
        exp_id = _get_field(cfg, "experiment_id", "EXP-?")
        cfg_hash = _get_field(cfg, "config_hash", "")
        result = execute_single(cfg, force_cold_cache=force_cold_cache)
        results.append(result)

        status = str(_get_field(result, "status", "UNKNOWN"))
        LOGGER.info(
            "Sweep experiment finished",
            extra={
                "module_id": "MOD-07",
                "stage": "sweep_run",
                "experiment_id": exp_id,
                "config_hash": cfg_hash,
                "status": status,
            },
        )
        if status == "FAILED" and halt_on_error:
            LOGGER.warning(
                "Halting remaining sweep experiments due to halt_on_error=True",
                extra={"module_id": "MOD-07", "stage": "sweep_run", "failed_experiment_id": exp_id},
            )
            break

    return results


def write_sweep_manifest(
    configs: list[Any],
    out_path: Path,
    results: list[Any] | None = None,
) -> Path:
    """Write tracked sweep matrix manifest JSON indexing experiments, hashes, and statuses."""
    result_by_exp: dict[str, Any] = {}
    if results is not None:
        for res in results:
            exp_id = str(_get_field(res, "experiment_id", ""))
            if exp_id:
                result_by_exp[exp_id] = res

    entries: list[dict[str, Any]] = []
    for cfg in configs:
        exp_id = str(_get_field(cfg, "experiment_id", ""))
        res = result_by_exp.get(exp_id)
        entry: dict[str, Any] = {
            "experiment_id": exp_id,
            "run_id": str(_get_field(cfg, "run_id", "")),
            "config_hash": str(_get_field(cfg, "config_hash", "")),
            "pipeline": _to_serializable(_get_field(cfg, "pipeline", {})),
            "status": str(_get_field(res, "status", "PLANNED")) if res is not None else "PLANNED",
            "cache_state": str(_get_field(res, "cache_state", "")) if res is not None else None,
        }
        entries.append(entry)

    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"n_experiments": len(entries), "experiments": entries}, indent=2), encoding="utf-8")
    return target
