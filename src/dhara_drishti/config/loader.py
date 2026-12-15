"""YAML/JSON ingestion and canonical configuration hashes."""

import json
from dataclasses import asdict, is_dataclass, replace
from datetime import date
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import yaml

from .schemas import CityConfig, ConfigValidationError, PipelineConfig, RunConfig, SweepConfig


class _ConfigLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = self.construct_object(key_node, deep=deep)
            try:
                if key in seen:
                    raise ConfigValidationError(f"Duplicate configuration key: {key!r}")
                seen.add(key)
            except TypeError as exc:
                raise ConfigValidationError("Configuration mapping keys must be scalar") from exc
        return super().construct_mapping(node, deep=deep)


def _read_mapping(path: Path) -> dict:
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_ConfigLoader)
    except (OSError, yaml.YAMLError, ConfigValidationError) as exc:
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
    payload = json.loads(json.dumps(config, default=_encode, allow_nan=False))
    pipe = payload.get("pipeline")
    if isinstance(pipe, dict):
        # Omit unset optional fields at default values so legacy B0/D3 config hashes remain invariant.
        if pipe.get("tophu_callback") is None:
            pipe.pop("tophu_callback", None)
        if pipe.get("goldstein_alpha") == 0.0:
            pipe.pop("goldstein_alpha", None)
    return payload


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
    city_path: Path,
    experiment_path: Path,
    *,
    overrides: dict | None = None,
    input_manifest: Path | None = None,
) -> RunConfig:
    """Read a city and run config, resolving run paths from the experiment file."""
    city_path, experiment_path = Path(city_path), Path(experiment_path)
    raw = _read_mapping(experiment_path)
    try:
        city = load_city_config(city_path)
        pipeline = PipelineConfig(**(raw.pop("pipeline") | (overrides or {})))
        for name in ("input_manifest", "output_dir"):
            if name in raw:
                if not isinstance(raw[name], str) or not raw[name].strip():
                    raise ConfigValidationError(f"{name} must be a non-empty path")
                raw[name] = (experiment_path.parent / raw[name]).resolve()
        if input_manifest is not None:
            raw["input_manifest"] = Path(input_manifest).resolve()
        config = RunConfig(city=city, pipeline=pipeline, **raw)
    except (TypeError, ValueError, KeyError) as exc:
        raise ConfigValidationError(f"{city_path} / {experiment_path}: {exc}") from exc
    return replace(config, config_hash=compute_config_hash(config))


def load_sweep_config(sweep_path: Path) -> SweepConfig:
    """Load and validate a parameter sweep without expanding or executing runs."""
    path = Path(sweep_path)
    try:
        return SweepConfig(**_read_mapping(path))
    except (TypeError, ValueError) as exc:
        raise ConfigValidationError(f"{path}: {exc}") from exc


def parse_pipeline_overrides(assignments: list[str]) -> dict:
    """Convert repeated CLI FIELD=VALUE arguments into pipeline overrides."""
    overrides = {}
    for assignment in assignments:
        field, separator, raw = assignment.partition("=")
        if not separator or not field or not raw or field in overrides:
            raise ConfigValidationError(f"Expected one FIELD=VALUE per override: {assignment!r}")
        try:
            overrides[field] = yaml.load(raw, Loader=_ConfigLoader)
        except yaml.YAMLError as exc:
            raise ConfigValidationError(f"Invalid value for {field}: {exc}") from exc
    return overrides
