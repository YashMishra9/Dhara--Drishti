"""Immutable configuration for the single-track LOS pipeline."""

import re
from dataclasses import dataclass
from datetime import date
from math import isfinite
from pathlib import Path


class ConfigValidationError(ValueError):
    """Invalid configuration supplied before execution."""


def validate_id(value: str, name: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value):
        raise ConfigValidationError(f"Invalid {name}: {value!r}")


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
        object.__setattr__(self, "aoi_bounds", tuple(self.aoi_bounds))
        west, south, east, north = self.aoi_bounds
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
            object.__setattr__(
                self, field, date.fromisoformat(value) if isinstance(value, str) else value
            )
        if (
            type(self.start_date) is not date
            or type(self.end_date) is not date
            or self.start_date >= self.end_date
        ):
            raise ConfigValidationError("start_date must precede end_date")
        if self.reference_latlon is not None:
            lat, lon = self.reference_latlon
            if not (south <= lat <= north and west <= lon <= east):
                raise ConfigValidationError("reference_latlon must be inside the AOI")
            object.__setattr__(self, "reference_latlon", (lat, lon))
        if self.reference_rc is not None:
            row, col = self.reference_rc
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

    def __post_init__(self) -> None:
        if self.vertical is not False:
            raise ConfigValidationError("Single-track runs support LOS only")
        if self.unwrapper not in ("snaphu", "tophu", "poisson_dct_synthetic"):
            raise ConfigValidationError("Unsupported unwrapper")
        if self.network_strategy not in ("dense_sbas", "redundant_k", "sparse_long_baseline"):
            raise ConfigValidationError("Unsupported network_strategy")
        if not 0 <= self.pre_unwrap_coherence_min <= 1:
            raise ConfigValidationError("pre_unwrap_coherence_min must lie in [0, 1]")
        if not isfinite(self.max_perp_baseline_m) or self.max_perp_baseline_m <= 0:
            raise ConfigValidationError("max_perp_baseline_m must be positive and finite")
        for name in ("multilook_looks", "coherence_window"):
            values = tuple(getattr(self, name))
            if len(values) != 2 or any(type(v) is not int or v < 1 for v in values):
                raise ConfigValidationError(f"{name} must contain two positive integers")
            object.__setattr__(self, name, values)
        if any(type(v) is not int or v < 1 for v in (self.max_temporal_days, self.redundant_k)):
            raise ConfigValidationError(
                "max_temporal_days and redundant_k must be positive integers"
            )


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
        validate_id(self.experiment_id, "experiment_id")
        if self.run_id is not None:
            validate_id(self.run_id, "run_id")
        object.__setattr__(self, "input_manifest", Path(self.input_manifest))
        object.__setattr__(self, "output_dir", Path(self.output_dir))
