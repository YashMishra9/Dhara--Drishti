"""Immutable configuration for the single-track LOS pipeline."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from math import isfinite
from pathlib import Path


class ConfigValidationError(ValueError):
    """Invalid configuration supplied before execution."""


def validate_id(value: str, name: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value):
        raise ConfigValidationError(f"Invalid {name}: {value!r}")


NETWORK_STRATEGIES = ("dense_sbas", "redundant_k", "sparse_long_baseline")
TOPHU_CALLBACKS = ("snaphu", "icu")


def _sequence(value, length: int, name: str) -> tuple:
    if not isinstance(value, (tuple, list)) or len(value) != length:
        raise ConfigValidationError(f"{name} must contain exactly {length} values")
    return tuple(value)


def _number(value, name: str):
    if type(value) not in (int, float) or not isfinite(value):
        raise ConfigValidationError(f"{name} must be a finite number")
    return value


def _positive_int(value, name: str) -> int:
    if type(value) is not int or value < 1:
        raise ConfigValidationError(f"{name} must be a positive integer")
    return value


def _looks(value, name: str) -> tuple[int, int]:
    first, second = _sequence(value, 2, name)
    return _positive_int(first, name), _positive_int(second, name)


def _max_perp(value):
    value = _number(value, "max_perp_baseline_m")
    if value <= 0:
        raise ConfigValidationError("max_perp_baseline_m must be positive")
    return value


def _coherence(value, *, sweep: bool = False):
    value = _number(value, "pre_unwrap_coherence_min")
    if not 0 <= value <= 1 or (sweep and value == 1):
        domain = "[0, 1)" if sweep else "[0, 1]"
        raise ConfigValidationError(f"pre_unwrap_coherence_min must lie in {domain}")
    return value


def _strategy(value):
    if value not in NETWORK_STRATEGIES:
        raise ConfigValidationError("Unsupported network_strategy")
    return value


def _tophu_callback(value):
    if value not in TOPHU_CALLBACKS:
        raise ConfigValidationError("Unsupported tophu_callback; expected 'snaphu' or 'icu'")
    return value


def _goldstein_alpha(value):
    value = _number(value, "goldstein_alpha")
    if not 0 <= value <= 1:
        raise ConfigValidationError("goldstein_alpha must lie in [0, 1]")
    return float(value)


SWEEP_LEVERS = {
    "network_strategy": _strategy,
    "max_perp_baseline_m": _max_perp,
    "max_temporal_days": lambda value: _positive_int(value, "max_temporal_days"),
    "redundant_k": lambda value: _positive_int(value, "redundant_k"),
    "multilook_looks": lambda value: _looks(value, "multilook_looks"),
    "pre_unwrap_coherence_min": lambda value: _coherence(value, sweep=True),
    "tophu_callback": _tophu_callback,
    "goldstein_alpha": _goldstein_alpha,
}


@dataclass(frozen=True)
class CityConfig:
    city_id: str
    aoi_bounds: tuple[float, float, float, float]
    utm_epsg: int
    relative_orbit: int
    direction: str
    start_date: date
    end_date: date
    reference_latlon: tuple[float, float] | None = None
    reference_rc: tuple[int, int] | None = None

    def __post_init__(self) -> None:
        validate_id(self.city_id, "city_id")
        bounds = tuple(
            _number(v, "aoi_bounds") for v in _sequence(self.aoi_bounds, 4, "aoi_bounds")
        )
        object.__setattr__(self, "aoi_bounds", bounds)
        west, south, east, north = bounds
        if not (-180 <= west < east <= 180 and -80 <= south < north <= 84):
            raise ConfigValidationError(
                "AOI must be an ordered WGS84 west/south/east/north box in UTM latitudes"
            )
        if type(self.utm_epsg) is not int or self.utm_epsg not in (
            *range(32601, 32661),
            *range(32701, 32761),
        ):
            raise ConfigValidationError("utm_epsg must be a WGS84 UTM EPSG code")
        if type(self.relative_orbit) is not int or not 1 <= self.relative_orbit <= 175:
            raise ConfigValidationError("relative_orbit must be an integer from 1 through 175")
        if self.direction not in ("ascending", "descending"):
            raise ConfigValidationError("direction must be ascending or descending")
        for field in ("start_date", "end_date"):
            value = getattr(self, field)
            if isinstance(value, str):
                try:
                    value = date.fromisoformat(value)
                except ValueError as exc:
                    raise ConfigValidationError(f"{field} must be an ISO date") from exc
            object.__setattr__(self, field, value)
        if (
            type(self.start_date) is not date
            or type(self.end_date) is not date
            or self.start_date >= self.end_date
        ):
            raise ConfigValidationError("start_date must precede end_date")
        if self.reference_latlon is not None:
            lat, lon = (
                _number(v, "reference_latlon")
                for v in _sequence(self.reference_latlon, 2, "reference_latlon")
            )
            if not (south <= lat <= north and west <= lon <= east):
                raise ConfigValidationError("reference_latlon must be inside the AOI")
            object.__setattr__(self, "reference_latlon", (lat, lon))
        if self.reference_rc is not None:
            row, col = _sequence(self.reference_rc, 2, "reference_rc")
            if any(type(v) is not int or v < 0 for v in (row, col)):
                raise ConfigValidationError("reference_rc must contain two non-negative integers")
            object.__setattr__(self, "reference_rc", (row, col))


@dataclass(frozen=True)
class PipelineConfig:
    unwrapper: str
    max_temporal_days: int
    max_perp_baseline_m: float
    network_strategy: str = "dense_sbas"
    redundant_k: int = 3
    multilook_looks: tuple[int, int] = (1, 1)
    pre_unwrap_coherence_min: float = 0.0
    coherence_window: tuple[int, int] = (5, 5)
    vertical: bool = False
    tophu_callback: str | None = None
    goldstein_alpha: float = 0.0

    def __post_init__(self) -> None:
        if self.vertical is not False:
            raise ConfigValidationError("Single-track runs support LOS only")
        if self.unwrapper not in ("snaphu", "tophu", "poisson_dct_synthetic"):
            raise ConfigValidationError("Unsupported unwrapper")
        if self.tophu_callback is not None:
            _tophu_callback(self.tophu_callback)
            if self.unwrapper != "tophu":
                raise ConfigValidationError("tophu_callback requires unwrapper='tophu'")
        object.__setattr__(self, "goldstein_alpha", _goldstein_alpha(self.goldstein_alpha))
        _strategy(self.network_strategy)
        _coherence(self.pre_unwrap_coherence_min)
        _max_perp(self.max_perp_baseline_m)
        for name in ("multilook_looks", "coherence_window"):
            object.__setattr__(self, name, _looks(getattr(self, name), name))
        _positive_int(self.max_temporal_days, "max_temporal_days")
        _positive_int(self.redundant_k, "redundant_k")


@dataclass(frozen=True, init=False)
class SweepConfig:
    """Validated lever grid with a fresh dictionary for the sweep runner."""

    _levers: tuple[tuple[str, tuple], ...]
    mode: str
    experiment_prefix: str
    halt_on_error: bool

    def __init__(
        self,
        levers: Mapping,
        mode: str = "one_at_a_time",
        experiment_prefix: str = "EXP",
        halt_on_error: bool = False,
    ) -> None:
        if not isinstance(levers, Mapping) or not levers:
            raise ConfigValidationError("levers must be a non-empty mapping")
        if mode not in ("one_at_a_time", "cartesian"):
            raise ConfigValidationError("mode must be one_at_a_time or cartesian")
        validate_id(experiment_prefix, "experiment_prefix")
        if type(halt_on_error) is not bool:
            raise ConfigValidationError("halt_on_error must be a boolean")
        grid = []
        for name, values in levers.items():
            if not isinstance(name, str) or name not in SWEEP_LEVERS:
                raise ConfigValidationError(f"Unsupported sweep lever: {name!r}")
            if not isinstance(values, (list, tuple)) or not values:
                raise ConfigValidationError(f"{name} must have a non-empty list of candidates")
            candidates = tuple(SWEEP_LEVERS[name](value) for value in values)
            if len(set(candidates)) != len(candidates):
                raise ConfigValidationError(f"{name} has duplicate candidates")
            grid.append((name, candidates))
        object.__setattr__(self, "_levers", tuple(sorted(grid)))
        object.__setattr__(self, "mode", mode)
        object.__setattr__(self, "experiment_prefix", experiment_prefix)
        object.__setattr__(self, "halt_on_error", halt_on_error)

    @property
    def levers(self) -> dict[str, tuple]:
        return dict(self._levers)


@dataclass(frozen=True)
class RunConfig:
    city: CityConfig
    pipeline: PipelineConfig
    input_manifest: Path
    output_dir: Path = Path("outputs")
    experiment_id: str = "B0"
    run_id: str | None = None
    config_hash: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.city, CityConfig) or not isinstance(self.pipeline, PipelineConfig):
            raise ConfigValidationError("RunConfig requires validated city and pipeline objects")
        validate_id(self.experiment_id, "experiment_id")
        if self.run_id is not None:
            validate_id(self.run_id, "run_id")
        for field in ("input_manifest", "output_dir"):
            value = getattr(self, field)
            if not isinstance(value, (str, Path)) or (isinstance(value, str) and not value.strip()):
                raise ConfigValidationError(f"{field} must be a non-empty path")
            object.__setattr__(self, field, Path(value))
