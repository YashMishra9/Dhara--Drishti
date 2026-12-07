"""Interferometric pair-network construction and graph connectivity checks (MOD-05).

Constructs Baseline (B0) dense/redundant SBAS networks as well as sparse
long-baseline candidate D3 lever graphs, and verifies topological connectivity
and matrix rank before generating interferograms.
"""

from __future__ import annotations

from collections import deque
import csv
from dataclasses import dataclass, field
from datetime import date
import json
import logging
from pathlib import Path
from typing import Any, Iterable, Literal

import numpy as np

LOGGER = logging.getLogger("dhara_drishti.interferometry.network")

VALID_STRATEGIES = ("dense_sbas", "redundant_k", "sparse_long_baseline")


class PairNetworkError(ValueError):
    """Raised when epoch metadata or network connectivity violates SBAS assumptions."""


@dataclass(frozen=True)
class EpochMeta:
    """Metadata for a single SAR acquisition epoch."""

    epoch_id: str
    acquisition_date: date
    perp_baseline_m: float = 0.0
    slc_path: Path | None = None

    @classmethod
    def from_any(cls, obj: Any) -> "EpochMeta":
        """Coerce a dict or compatible MOD-04 EpochMeta-like object."""
        if isinstance(obj, cls):
            return obj
        if isinstance(obj, dict):
            raw_date = obj["acquisition_date"]
            parsed_date = date.fromisoformat(raw_date) if isinstance(raw_date, str) else raw_date
            slc = Path(obj["slc_path"]) if obj.get("slc_path") is not None else None
            return cls(
                epoch_id=str(obj["epoch_id"]),
                acquisition_date=parsed_date,
                perp_baseline_m=float(obj.get("perp_baseline_m", 0.0)),
                slc_path=slc,
            )
        raw_date = getattr(obj, "acquisition_date")
        parsed_date = date.fromisoformat(raw_date) if isinstance(raw_date, str) else raw_date
        raw_slc = getattr(obj, "slc_path", None)
        return cls(
            epoch_id=str(getattr(obj, "epoch_id")),
            acquisition_date=parsed_date,
            perp_baseline_m=float(getattr(obj, "perp_baseline_m", 0.0)),
            slc_path=Path(raw_slc) if raw_slc is not None else None,
        )


@dataclass(frozen=True)
class NetworkConfig:
    """Configuration governing interferometric pair selection (MOD-05)."""

    strategy: Literal["dense_sbas", "redundant_k", "sparse_long_baseline"] = "dense_sbas"
    max_temporal_days: int = 48
    min_temporal_days: int = 1
    max_perp_baseline_m: float = 200.0
    redundant_k: int = 2
    long_baseline_min_days: int = 180
    long_baseline_max_days: int = 730
    long_baseline_max_perp_m: float = 5.0
    require_connected: bool = True

    def __post_init__(self) -> None:
        if self.strategy not in VALID_STRATEGIES:
            raise PairNetworkError(
                f"Unsupported network strategy {self.strategy!r}; expected one of {VALID_STRATEGIES}."
            )
        if self.min_temporal_days < 0:
            raise PairNetworkError("min_temporal_days must be non-negative.")
        if self.max_temporal_days < self.min_temporal_days:
            raise PairNetworkError("max_temporal_days must be >= min_temporal_days.")
        if self.max_perp_baseline_m <= 0:
            raise PairNetworkError("max_perp_baseline_m must be positive.")
        if self.redundant_k < 1:
            raise PairNetworkError("redundant_k must be >= 1.")
        if self.long_baseline_min_days < 1 or self.long_baseline_max_days < self.long_baseline_min_days:
            raise PairNetworkError("Invalid long_baseline day bounds.")
        if self.long_baseline_max_perp_m <= 0:
            raise PairNetworkError("long_baseline_max_perp_m must be positive.")

    @classmethod
    def from_any(cls, obj: Any) -> "NetworkConfig":
        """Create NetworkConfig from a mapping, dataclass, or MOD-01 PipelineConfig object."""
        if isinstance(obj, cls):
            return obj
        if isinstance(obj, dict):
            return cls(**{k: v for k, v in obj.items() if k in cls.__dataclass_fields__})
        kwargs: dict[str, Any] = {}
        for name in cls.__dataclass_fields__:
            if hasattr(obj, name):
                kwargs[name] = getattr(obj, name)
        if "network_strategy" in dir(obj) and hasattr(obj, "network_strategy") and "strategy" not in kwargs:
            kwargs["strategy"] = getattr(obj, "network_strategy")
        return cls(**kwargs)


@dataclass(frozen=True)
class PairEdge:
    """Directed interferometric pair (primary -> secondary, earlier -> later date)."""

    primary_idx: int
    secondary_idx: int
    primary_id: str
    secondary_id: str
    primary_date: date
    secondary_date: date
    temporal_baseline_days: int
    perp_baseline_m: float

    @property
    def pair_id(self) -> str:
        """Canonical YYYYMMDD_YYYYMMDD identifier."""
        return f"{self.primary_date:%Y%m%d}_{self.secondary_date:%Y%m%d}"


@dataclass(frozen=True)
class PairNetwork:
    """Validated interferometric pair graph and its SBAS incidence structure."""

    strategy: str
    epochs: tuple[EpochMeta, ...]
    edges: tuple[PairEdge, ...]
    connected_components: tuple[tuple[str, ...], ...]
    matrix_rank: int
    triangle_count: int
    acquisition_gaps_days: tuple[int, ...] = field(default_factory=tuple)

    @property
    def is_connected(self) -> bool:
        """Return True iff all epochs belong to a single connected component."""
        return len(self.connected_components) == 1 and self.matrix_rank == len(self.epochs) - 1

    def build_incidence_matrix(self) -> np.ndarray:
        """Return (n_pairs, n_epochs) phase-difference design matrix (-1 primary, +1 secondary)."""
        mat = np.zeros((len(self.edges), len(self.epochs)), dtype=np.float64)
        for row, edge in enumerate(self.edges):
            mat[row, edge.primary_idx] = -1.0
            mat[row, edge.secondary_idx] = 1.0
        return mat

    def summary_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary of graph topology (no array blobs)."""
        return {
            "strategy": self.strategy,
            "n_epochs": len(self.epochs),
            "n_pairs": len(self.edges),
            "n_components": len(self.connected_components),
            "matrix_rank": self.matrix_rank,
            "required_rank": max(0, len(self.epochs) - 1),
            "is_connected": self.is_connected,
            "triangle_count": self.triangle_count,
            "max_gap_days": max(self.acquisition_gaps_days, default=0),
        }


def save_pair_network_manifest(network: PairNetwork, out_dir: Path) -> tuple[Path, Path]:
    """Persist PairNetwork edge list CSV and summary JSON (`DOC03` tracked manifest)."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    csv_path = target_dir / "pair_network.csv"
    json_path = target_dir / "pair_network.json"

    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "pair_id",
                "primary_id",
                "secondary_id",
                "primary_date",
                "secondary_date",
                "temporal_baseline_days",
                "perp_baseline_m",
            ]
        )
        for edge in network.edges:
            writer.writerow(
                [
                    edge.pair_id,
                    edge.primary_id,
                    edge.secondary_id,
                    edge.primary_date.isoformat(),
                    edge.secondary_date.isoformat(),
                    edge.temporal_baseline_days,
                    f"{edge.perp_baseline_m:.3f}",
                ]
            )

    payload = {
        **network.summary_dict(),
        "epochs": [
            {
                "epoch_id": ep.epoch_id,
                "acquisition_date": ep.acquisition_date.isoformat(),
                "perp_baseline_m": ep.perp_baseline_m,
            }
            for ep in network.epochs
        ],
        "pairs": [
            {
                "pair_id": e.pair_id,
                "primary_id": e.primary_id,
                "secondary_id": e.secondary_id,
                "temporal_baseline_days": e.temporal_baseline_days,
                "perp_baseline_m": e.perp_baseline_m,
            }
            for e in network.edges
        ],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return json_path, csv_path


def _find_connected_components(n_nodes: int, edges: Iterable[PairEdge], epochs: list[EpochMeta]) -> list[tuple[str, ...]]:
    """Compute connected components via BFS in chronological node order."""
    adj: list[list[int]] = [[] for _ in range(n_nodes)]
    for edge in edges:
        adj[edge.primary_idx].append(edge.secondary_idx)
        adj[edge.secondary_idx].append(edge.primary_idx)

    visited = [False] * n_nodes
    components: list[tuple[str, ...]] = []
    for start in range(n_nodes):
        if visited[start]:
            continue
        queue: deque[int] = deque([start])
        visited[start] = True
        nodes: list[int] = []
        while queue:
            cur = queue.popleft()
            nodes.append(cur)
            for nxt in adj[cur]:
                if not visited[nxt]:
                    visited[nxt] = True
                    queue.append(nxt)
        nodes.sort()
        components.append(tuple(epochs[i].epoch_id for i in nodes))
    return components


def _count_triangles(n_nodes: int, edges: list[PairEdge]) -> int:
    """Count unique closed epoch triplets (i < j < k) formed by the pair network."""
    edge_set = {(edge.primary_idx, edge.secondary_idx) for edge in edges}
    triangles = 0
    for i in range(n_nodes):
        for j in range(i + 1, n_nodes):
            if (i, j) not in edge_set:
                continue
            for k in range(j + 1, n_nodes):
                if (j, k) in edge_set and (i, k) in edge_set:
                    triangles += 1
    return triangles


def _select_edges(epochs: list[EpochMeta], cfg: NetworkConfig) -> list[PairEdge]:
    """Select ordered pairs according to NetworkConfig.strategy."""
    n = len(epochs)
    edges: list[PairEdge] = []

    if cfg.strategy == "dense_sbas":
        for i in range(n):
            for j in range(i + 1, n):
                dt = (epochs[j].acquisition_date - epochs[i].acquisition_date).days
                db = epochs[j].perp_baseline_m - epochs[i].perp_baseline_m
                if cfg.min_temporal_days <= dt <= cfg.max_temporal_days and abs(db) <= cfg.max_perp_baseline_m:
                    edges.append(
                        PairEdge(
                            primary_idx=i,
                            secondary_idx=j,
                            primary_id=epochs[i].epoch_id,
                            secondary_id=epochs[j].epoch_id,
                            primary_date=epochs[i].acquisition_date,
                            secondary_date=epochs[j].acquisition_date,
                            temporal_baseline_days=dt,
                            perp_baseline_m=db,
                        )
                    )
        return edges

    if cfg.strategy == "redundant_k":
        for i in range(n):
            linked = 0
            for j in range(i + 1, n):
                dt = (epochs[j].acquisition_date - epochs[i].acquisition_date).days
                db = epochs[j].perp_baseline_m - epochs[i].perp_baseline_m
                if cfg.min_temporal_days <= dt <= cfg.max_temporal_days and abs(db) <= cfg.max_perp_baseline_m:
                    edges.append(
                        PairEdge(
                            primary_idx=i,
                            secondary_idx=j,
                            primary_id=epochs[i].epoch_id,
                            secondary_id=epochs[j].epoch_id,
                            primary_date=epochs[i].acquisition_date,
                            secondary_date=epochs[j].acquisition_date,
                            temporal_baseline_days=dt,
                            perp_baseline_m=db,
                        )
                    )
                    linked += 1
                    if linked >= cfg.redundant_k:
                        break
        return edges

    # "sparse_long_baseline": prefer long temporal, short perpendicular baseline pairs.
    for i in range(n):
        for j in range(i + 1, n):
            dt = (epochs[j].acquisition_date - epochs[i].acquisition_date).days
            db = epochs[j].perp_baseline_m - epochs[i].perp_baseline_m
            if (
                cfg.long_baseline_min_days <= dt <= cfg.long_baseline_max_days
                and abs(db) <= cfg.long_baseline_max_perp_m
            ):
                edges.append(
                    PairEdge(
                        primary_idx=i,
                        secondary_idx=j,
                        primary_id=epochs[i].epoch_id,
                        secondary_id=epochs[j].epoch_id,
                        primary_date=epochs[i].acquisition_date,
                        secondary_date=epochs[j].acquisition_date,
                        temporal_baseline_days=dt,
                        perp_baseline_m=db,
                    )
                )
    return edges


def build_pair_network(
    epochs: list[EpochMeta] | Iterable[Any],
    strategy: NetworkConfig | dict[str, Any],
) -> PairNetwork:
    """Build and validate a connected interferometric pair graph for SBAS inversion.

    Raises PairNetworkError loudly when fewer than two valid epochs are provided,
    duplicate epoch identifiers/dates appear, zero pairs match baseline thresholds,
    or the resulting network is disconnected (`rank < N - 1`).
    """
    cfg = NetworkConfig.from_any(strategy)
    normalized = [EpochMeta.from_any(ep) for ep in epochs]
    if len(normalized) < 2:
        raise PairNetworkError(f"At least 2 SAR epochs are required; got {len(normalized)}.")

    seen_ids: set[str] = set()
    for ep in normalized:
        if ep.epoch_id in seen_ids:
            raise PairNetworkError(f"Duplicate epoch_id detected: {ep.epoch_id!r}.")
        seen_ids.add(ep.epoch_id)

    sorted_epochs = sorted(normalized, key=lambda ep: (ep.acquisition_date, ep.epoch_id))
    seen_dates = [ep.acquisition_date for ep in sorted_epochs]
    if len(set(seen_dates)) != len(seen_dates):
        raise PairNetworkError("Duplicate acquisition_date values in same-track stack.")

    gaps = tuple(
        (sorted_epochs[i + 1].acquisition_date - sorted_epochs[i].acquisition_date).days
        for i in range(len(sorted_epochs) - 1)
    )

    edges = _select_edges(sorted_epochs, cfg)
    if not edges:
        raise PairNetworkError(
            f"Strategy {cfg.strategy!r} produced 0 interferometric pairs over {len(sorted_epochs)} epochs "
            f"(max_gap_days={max(gaps, default=0)})."
        )

    components = _find_connected_components(len(sorted_epochs), edges, sorted_epochs)
    mat = np.zeros((len(edges), len(sorted_epochs)), dtype=np.float64)
    for row, edge in enumerate(edges):
        mat[row, edge.primary_idx] = -1.0
        mat[row, edge.secondary_idx] = 1.0
    rank = int(np.linalg.matrix_rank(mat))
    expected_rank = len(sorted_epochs) - 1

    network = PairNetwork(
        strategy=cfg.strategy,
        epochs=tuple(sorted_epochs),
        edges=tuple(edges),
        connected_components=tuple(components),
        matrix_rank=rank,
        triangle_count=_count_triangles(len(sorted_epochs), edges),
        acquisition_gaps_days=gaps,
    )

    LOGGER.info(
        "Built interferometric pair network",
        extra={
            "module_id": "MOD-05",
            "stage": "pair_network",
            **network.summary_dict(),
        },
    )

    if cfg.require_connected and not network.is_connected:
        raise PairNetworkError(
            f"Disconnected pair network: {len(components)} components, "
            f"matrix rank {rank} < {expected_rank}, max acquisition gap {max(gaps, default=0)} days. "
            f"Components: {components}."
        )

    return network
