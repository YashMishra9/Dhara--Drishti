"""Triplet phase-closure diagnostics for unwrapping-error screening (MOD-06).

Evaluates closed phase triplets (phi_ij + phi_jk - phi_ik) across redundant
interferogram triangles to quantify unwrapping loop-closure consistency without
equating closure or coherence alone with absolute geophysical accuracy.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np

from dhara_drishti.interferometry.network import PairNetwork

LOGGER = logging.getLogger("dhara_drishti.deformation.closure")


@dataclass(frozen=True)
class ClosureTriplet:
    """Indices and IDs forming one closed phase triangle (i -> j -> k vs i -> k)."""

    edge_ij: int
    edge_jk: int
    edge_ik: int
    pair_ij: str
    pair_jk: str
    pair_ik: str


@dataclass(frozen=True)
class PhaseClosureReport:
    """Summary and per-pixel diagnostics from phase-closure triplet checks."""

    n_triplets: int
    mean_abs_closure_rad: np.ndarray
    rms_closure_rad: np.ndarray
    outlier_triplet_fraction: np.ndarray
    closure_failure_mask: np.ndarray
    triplet_tolerance_rad: float

    def summary_dict(self) -> dict[str, Any]:
        """Return compact JSON-serializable closure diagnostics."""
        valid = np.isfinite(self.mean_abs_closure_rad)
        median_abs = float(np.nanmedian(self.mean_abs_closure_rad[valid])) if np.any(valid) else 0.0
        fail_rate = float(np.mean(self.closure_failure_mask[valid])) if np.any(valid) else 0.0
        return {
            "n_triplets": self.n_triplets,
            "triplet_tolerance_rad": self.triplet_tolerance_rad,
            "median_abs_closure_rad": median_abs,
            "pixel_closure_failure_rate": fail_rate,
        }


def find_closure_triplets(network: PairNetwork) -> tuple[ClosureTriplet, ...]:
    """Identify all closed epoch triplets (i < j < k) present in PairNetwork."""
    edge_lookup: dict[tuple[int, int], tuple[int, str]] = {}
    for idx, edge in enumerate(network.edges):
        edge_lookup[(edge.primary_idx, edge.secondary_idx)] = (idx, edge.pair_id)

    n = len(network.epochs)
    triplets: list[ClosureTriplet] = []
    for i in range(n):
        for j in range(i + 1, n):
            ij = edge_lookup.get((i, j))
            if ij is None:
                continue
            for k in range(j + 1, n):
                jk = edge_lookup.get((j, k))
                ik = edge_lookup.get((i, k))
                if jk is not None and ik is not None:
                    triplets.append(
                        ClosureTriplet(
                            edge_ij=ij[0],
                            edge_jk=jk[0],
                            edge_ik=ik[0],
                            pair_ij=ij[1],
                            pair_jk=jk[1],
                            pair_ik=ik[1],
                        )
                    )
    return tuple(triplets)


def evaluate_phase_closure(
    unwrapped_phase_rad: np.ndarray,
    network: PairNetwork,
    valid_mask: np.ndarray | None = None,
    triplet_tolerance_rad: float = 0.5,
) -> PhaseClosureReport:
    """Compute per-pixel triplet closure residuals across an unwrapped stack."""
    if triplet_tolerance_rad <= 0:
        raise ValueError(f"triplet_tolerance_rad must be positive; got {triplet_tolerance_rad}.")

    phi = np.asarray(unwrapped_phase_rad, dtype=np.float64)
    if phi.ndim != 3 or phi.shape[0] != len(network.edges):
        raise ValueError(
            f"Expected (n_pairs={len(network.edges)}, H, W) array; got shape {phi.shape}."
        )

    _, height, width = phi.shape
    mask = np.all(np.isfinite(phi), axis=0) if valid_mask is None else np.asarray(valid_mask, dtype=bool)
    triplets = find_closure_triplets(network)

    if not triplets:
        zeros = np.full((height, width), np.nan, dtype=np.float32)
        zeros[mask] = 0.0
        return PhaseClosureReport(
            n_triplets=0,
            mean_abs_closure_rad=zeros,
            rms_closure_rad=zeros.copy(),
            outlier_triplet_fraction=zeros.copy(),
            closure_failure_mask=np.zeros((height, width), dtype=bool),
            triplet_tolerance_rad=triplet_tolerance_rad,
        )

    sum_abs = np.zeros((height, width), dtype=np.float64)
    sum_sq = np.zeros((height, width), dtype=np.float64)
    outliers = np.zeros((height, width), dtype=np.int32)

    for tri in triplets:
        closure = phi[tri.edge_ij] + phi[tri.edge_jk] - phi[tri.edge_ik]
        abs_c = np.abs(closure)
        sum_abs += np.where(mask, abs_c, 0.0)
        sum_sq += np.where(mask, closure * closure, 0.0)
        outliers += np.where(mask & (abs_c > triplet_tolerance_rad), 1, 0)

    n_tri = float(len(triplets))
    mean_abs = np.full((height, width), np.nan, dtype=np.float32)
    rms = np.full((height, width), np.nan, dtype=np.float32)
    outlier_frac = np.full((height, width), np.nan, dtype=np.float32)

    mean_abs[mask] = (sum_abs[mask] / n_tri).astype(np.float32)
    rms[mask] = np.sqrt(sum_sq[mask] / n_tri).astype(np.float32)
    outlier_frac[mask] = (outliers[mask] / n_tri).astype(np.float32)

    # Pixel fails closure screening if median/majority of triplets exceed tolerance.
    failure_mask = np.zeros((height, width), dtype=bool)
    failure_mask[mask] = outlier_frac[mask] > 0.25

    report = PhaseClosureReport(
        n_triplets=len(triplets),
        mean_abs_closure_rad=mean_abs,
        rms_closure_rad=rms,
        outlier_triplet_fraction=outlier_frac,
        closure_failure_mask=failure_mask,
        triplet_tolerance_rad=triplet_tolerance_rad,
    )
    LOGGER.info(
        "Evaluated phase closure triplets",
        extra={"module_id": "MOD-06", "stage": "closure", **report.summary_dict()},
    )
    return report
