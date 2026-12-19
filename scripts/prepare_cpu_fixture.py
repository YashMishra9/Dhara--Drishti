"""Materialize the deterministic synthetic bowl in tests/test_deformation.py for MOD-07."""

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from dhara_drishti.acquisition.manifest import sha256_file
from dhara_drishti.deformation import SENTINEL1_C_BAND_WAVELENGTH_M


def prepare(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    target = root / "inputs.json"
    cube = root / "cube.npy"
    if target.exists() or cube.exists():
        if (
            target.is_file()
            and cube.is_file()
            and json.loads(target.read_text())["artifacts"][0]["sha256"] == sha256_file(cube)
        ):
            return target
        raise ValueError("Incomplete or changed fixture. Preserve it and use a new workspace.")
    days = [0, 36, 72, 108, 144, 180, 216, 252, 288, 360]
    y, x = np.mgrid[:32, :32]
    v = -35 * np.exp(-((y - 16) ** 2 + (x - 16) ** 2) / 50)
    phase = np.random.default_rng(123).uniform(-np.pi, np.pi, size=v.shape)
    scale = -4 * np.pi / SENTINEL1_C_BAND_WAVELENGTH_M / 365.25 / 1000
    with cube.open("xb") as stream:
        np.save(stream, np.stack([np.exp(1j * (phase + scale * d * (v - v[0, 0]))) for d in days]))
    payload = {
        "mode": "synthetic",
        "product_type": "SYNTHETIC_SLC",
        "city_id": "synthetic",
        "relative_orbit": 1,
        "direction": "ascending",
        "crs_epsg": 32643,
        "transform": [25, 0, 500000, 0, -25, 3200000],
        "epochs": [
            {
                "epoch_id": f"E{i:02}",
                "acquisition_date": (date(2024, 1, 1) + timedelta(days=d)).isoformat(),
                "perp_baseline_m": 0,
            }
            for i, d in enumerate(days)
        ],
        "slc_cube_path": cube.name,
        "artifacts": [{"path": cube.name, "sha256": sha256_file(cube)}],
        "generator": "scripts/prepare_cpu_fixture.py",
        "seed": 123,
    }
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, indent=2)
    return target


if __name__ == "__main__":
    print(prepare(Path(__file__).resolve().parents[1] / "tmp/processing-inputs/bowl"))
