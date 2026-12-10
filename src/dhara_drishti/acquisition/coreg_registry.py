"""Build and validate MOD-03 `staged_coreg` manifests from coregistered ISCE stacks."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dhara_drishti.acquisition.manifest import InputManifest, load_input_manifest, sha256_file
from dhara_drishti.config import CityConfig


def _portable_path(target: Path, base_dir: Path) -> str:
    resolved_target = target.resolve()
    resolved_base = base_dir.resolve()
    try:
        rel = os.path.relpath(resolved_target, resolved_base)
    except ValueError:
        return resolved_target.as_posix()
    return Path(rel).as_posix()


def _extract_epochs(coreg_dir: Path, epochs_source: Path | None) -> list[dict[str, Any]]:
    meta_path = (
        Path(epochs_source).resolve()
        if epochs_source is not None
        else coreg_dir / "coreg_stack_manifest.json"
    )
    if not meta_path.is_file():
        raise FileNotFoundError(
            f"Coregistration epoch metadata not found: {meta_path}. "
            "Supply --coreg-manifest pointing to coreg_stack_manifest.json."
        )
    raw_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    raw_epochs = raw_meta.get("epochs") if isinstance(raw_meta, dict) else None
    if not isinstance(raw_epochs, list) or len(raw_epochs) < 3:
        raise ValueError(f"Expected >= 3 epochs inside {meta_path}")
    cleaned: list[dict[str, Any]] = []
    for item in raw_epochs:
        if not isinstance(item, dict):
            raise ValueError(f"Invalid epoch entry inside {meta_path}: {item!r}")
        cleaned.append(
            {
                "epoch_id": str(item["epoch_id"]),
                "acquisition_date": str(item["acquisition_date"]),
                "perp_baseline_m": float(item.get("perp_baseline_m", 0.0)),
            }
        )
    cleaned.sort(key=lambda row: row["acquisition_date"])
    return cleaned


def build_staged_coreg_manifest(
    city: CityConfig,
    coreg_dir: Path,
    manifest_out: Path,
    *,
    coreg_manifest: Path | None = None,
) -> tuple[Path, InputManifest]:
    """Inventory every regular file inside `coreg_dir` and validate a `staged_coreg` manifest."""
    resolved_coreg = Path(coreg_dir).resolve()
    if not resolved_coreg.is_dir():
        raise FileNotFoundError(f"Coregistered stack directory does not exist: {resolved_coreg}")
    if Path(coreg_dir).is_symlink() or resolved_coreg.is_symlink():
        raise ValueError(f"Coregistered stack directory must not be a symlink: {coreg_dir}")

    entries = list(resolved_coreg.rglob("*"))
    if any(entry.is_symlink() for entry in entries):
        raise ValueError(
            f"Symlinks are disallowed inside staged_coreg directory {resolved_coreg} (MOD-03)"
        )
    files = sorted(entry for entry in entries if entry.is_file())
    if not files:
        raise ValueError(f"Coregistered stack directory contains no files: {resolved_coreg}")

    epochs = _extract_epochs(resolved_coreg, coreg_manifest)
    resolved_out = Path(manifest_out).resolve()
    base_dir = resolved_out.parent
    base_dir.mkdir(parents=True, exist_ok=True)

    payload: dict[str, Any] = {
        "mode": "staged_coreg",
        "product_type": "SLC",
        "geometry": "radar",
        "city_id": city.city_id,
        "relative_orbit": int(city.relative_orbit),
        "direction": city.direction,
        "crs_epsg": int(city.utm_epsg),
        "transform": None,
        "coreg_dir": _portable_path(resolved_coreg, base_dir),
        "epochs": epochs,
        "artifacts": [
            {
                "path": _portable_path(path, base_dir),
                "sha256": sha256_file(path),
            }
            for path in files
        ],
    }
    resolved_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    validated = load_input_manifest(resolved_out, city, raw=payload)
    return resolved_out, validated
