"""Read and verify a local, pre-staged input manifest."""

import json
import re
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from math import isfinite
from pathlib import Path

from dhara_drishti.config import CityConfig
from dhara_drishti.config.schemas import validate_id


@dataclass(frozen=True)
class Epoch:
    epoch_id: str
    acquisition_date: date
    perp_baseline_m: float


@dataclass(frozen=True)
class Artifact:
    path: Path
    sha256: str


@dataclass(frozen=True)
class InputManifest:
    mode: str
    epochs: tuple[Epoch, ...]
    crs_epsg: int
    transform: tuple[float, float, float, float, float, float] | None
    artifacts: tuple[Artifact, ...]
    slc_cube_path: Path | None = None
    coreg_dir: Path | None = None


def load_input_manifest(path: Path, city: CityConfig, *, raw: dict | None = None) -> InputManifest:
    """Resolve paths relative to the input manifest and validate the city/stack contract."""
    try:
        if raw is None:
            raw = json.loads(path.read_text(encoding="utf-8"))
        if raw["city_id"] != city.city_id or raw["crs_epsg"] != city.utm_epsg:
            raise ValueError("manifest city and UTM CRS must match the run configuration")
        if raw["relative_orbit"] != city.relative_orbit or raw["direction"] != city.direction:
            raise ValueError("manifest track and direction must match the run configuration")
        mode = raw["mode"]
        if (mode, raw["product_type"]) not in (
            ("synthetic", "SYNTHETIC_SLC"),
            ("staged_coreg", "SLC"),
        ):
            raise ValueError("expected a synthetic SLC fixture or a pre-coregistered SLC stack")
        epochs = tuple(
            Epoch(
                item["epoch_id"],
                date.fromisoformat(item["acquisition_date"]),
                float(item["perp_baseline_m"]),
            )
            for item in raw["epochs"]
        )
        for epoch in epochs:
            validate_id(epoch.epoch_id, "epoch_id")
            if not city.start_date <= epoch.acquisition_date <= city.end_date or not isfinite(
                epoch.perp_baseline_m
            ):
                raise ValueError(f"invalid date or perpendicular baseline for {epoch.epoch_id}")
        dates = tuple(epoch.acquisition_date for epoch in epochs)
        if (
            len(epochs) < 3
            or dates != tuple(sorted(set(dates)))
            or len({e.epoch_id for e in epochs}) != len(epochs)
        ):
            raise ValueError("need at least three unique epochs in strictly increasing date order")
        raw_transform = raw["transform"]
        if raw_transform is None and mode == "staged_coreg" and raw.get("geometry") == "radar":
            transform = None
        else:
            transform = tuple(float(v) for v in raw_transform)
            a, b, _, d, e, _ = transform
            if not all(map(isfinite, transform)) or not isfinite(a * e - b * d) or a * e == b * d:
                raise ValueError("transform must be a finite, invertible affine")
        artifacts = tuple(
            Artifact((path.parent / item["path"]).resolve(), item["sha256"])
            for item in raw["artifacts"]
        )
        paths = {item.path for item in artifacts}
        if not artifacts or len(paths) != len(artifacts):
            raise ValueError("manifest requires unique artifacts")
        for item in artifacts:
            if not item.path.is_file() or not re.fullmatch(r"[0-9a-f]{64}", item.sha256):
                raise ValueError(f"missing file or invalid SHA-256: {item.path}")
        if mode == "synthetic":
            cube = (path.parent / raw["slc_cube_path"]).resolve()
            if cube not in paths:
                raise ValueError("slc_cube_path must be listed in artifacts")
            return InputManifest(
                mode, epochs, city.utm_epsg, transform, artifacts, slc_cube_path=cube
            )
        coreg_dir = (path.parent / raw["coreg_dir"]).resolve()
        if not coreg_dir.is_dir() or not all(p.is_relative_to(coreg_dir) for p in paths):
            raise ValueError("coreg_dir must contain the declared artifacts")
        return InputManifest(mode, epochs, city.utm_epsg, transform, artifacts, coreg_dir=coreg_dir)
    except (OSError, TypeError, ValueError, KeyError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def verify_inputs(inputs: InputManifest) -> None:
    verify_artifacts(inputs.artifacts)


def verify_artifacts(artifacts: tuple[Artifact, ...]) -> None:
    for item in artifacts:
        if sha256_file(item.path) != item.sha256:
            raise ValueError(f"SHA-256 mismatch: {item.path}")


def sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
