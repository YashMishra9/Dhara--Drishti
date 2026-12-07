"""YAML/JSON ingestion and canonical configuration hashes."""

import json
from dataclasses import asdict, is_dataclass, replace
from datetime import date
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import yaml

from .schemas import CityConfig, ConfigValidationError, PipelineConfig, RunConfig


def _read_mapping(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigValidationError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigValidationError(f"{path}: expected a configuration mapping")
    return data


def _encode(value):
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return model_dump(mode="json")
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, SimpleNamespace):
        return vars(value)
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def config_payload(config: RunConfig) -> dict:
    return json.loads(json.dumps(config, default=_encode, allow_nan=False))


def compute_config_hash(config: RunConfig) -> str:
    """Hash processing settings independently of run labels and the output directory."""
    payload = config_payload(config)
    for key in ("config_hash", "run_id", "experiment_id", "output_dir"):
        payload.pop(key, None)
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_city_config(path: Path) -> CityConfig:
    path = Path(path)
    try:
        return CityConfig(**_read_mapping(path))
    except (TypeError, ValueError) as exc:
        raise ConfigValidationError(f"{path}: {exc}") from exc


def load_run_config(
    city_path: Path, experiment_path: Path, *, overrides: dict | None = None
) -> RunConfig:
    """Read a city and run config, resolving run paths from the experiment file."""
    city_path, experiment_path = Path(city_path), Path(experiment_path)
    raw = _read_mapping(experiment_path)
    try:
        city = load_city_config(city_path)
        pipeline = PipelineConfig(**(raw.pop("pipeline") | (overrides or {})))
        for name in ("input_manifest", "output_dir"):
            if name in raw:
                raw[name] = (experiment_path.parent / raw[name]).resolve()
        config = RunConfig(city=city, pipeline=pipeline, **raw)
    except (TypeError, ValueError, KeyError) as exc:
        raise ConfigValidationError(f"{city_path} / {experiment_path}: {exc}") from exc
    return replace(config, config_hash=compute_config_hash(config))
