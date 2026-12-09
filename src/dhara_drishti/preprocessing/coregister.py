"""Validate the co-registered stack at the MOD-04/MOD-05 boundary."""

import importlib.util
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from dhara_drishti.acquisition.manifest import Epoch, InputManifest
from dhara_drishti.config import RunConfig
from dhara_drishti.telemetry.profiler import CostLedger


def unwrapper_available(name: str) -> bool:
    """Return True if an external CLI binary or Python package exists for ``name``."""
    return shutil.which(name) is not None or importlib.util.find_spec(name) is not None


@dataclass(frozen=True)
class CoregStackManifest:
    epochs: tuple[Epoch, ...]
    crs_epsg: int | None
    transform: tuple[float, float, float, float, float, float] | None
    coreg_dir: Path | None
    slc_cube: np.ndarray | None = None


def prepare_and_coregister(
    inputs: InputManifest, config: RunConfig, work_dir: Path, ledger: CostLedger
) -> CoregStackManifest:
    """Open a pre-coregistered stack or the explicitly synthetic in-memory fixture."""
    cube = None
    if inputs.mode == "synthetic":
        if config.pipeline.unwrapper != "poisson_dct_synthetic":
            raise ValueError("A synthetic SLC fixture requires the synthetic unwrapper")
        cube = np.load(inputs.slc_cube_path, mmap_mode="r", allow_pickle=False)
        if cube.ndim != 3 or len(cube) != len(inputs.epochs) or not np.iscomplexobj(cube):
            raise ValueError("Synthetic SLC must be a complex (epochs, rows, cols) NumPy cube")
        if config.city.reference_rc is None:
            raise ValueError("Synthetic runs require an explicit reference_rc")
        row, col = config.city.reference_rc
        if row >= cube.shape[1] or col >= cube.shape[2]:
            raise ValueError("reference_rc is outside the synthetic SLC grid")
    else:
        if config.pipeline.unwrapper == "poisson_dct_synthetic":
            raise ValueError("Synthetic unwrapping is restricted to synthetic inputs")
        if not unwrapper_available(config.pipeline.unwrapper):
            raise FileNotFoundError(f"Unwrapper not found on PATH: {config.pipeline.unwrapper}")
    return CoregStackManifest(
        inputs.epochs, inputs.crs_epsg, inputs.transform, inputs.coreg_dir, cube
    )
