"""REC-3.6: Opt-in post-completion storage-aware scratch pruning for CPU runs."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

TRANSIENT_SCRATCH_SUBDIRS = (
    "merged/SLC",
    "merged/geom_reference",
    "stack/SLC",
    "ESD",
    "coarse_interferograms",
    "geom_reference",
    "reference",
    "secondarys",
    "baselines",
)


@dataclass(frozen=True)
class ScratchPruneResult:
    """Audit record describing bytes freed and paths removed/retained."""

    run_dir: Path
    dry_run: bool
    removed_paths: tuple[str, ...]
    freed_bytes: int
    retained_outputs: tuple[str, ...]


def _tree_bytes(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            total += item.stat().st_size
    return total


def prune_completed_scratch(run_dir: Path, *, dry_run: bool = False) -> ScratchPruneResult:
    """Remove bulky ISCE2 transient scratch directories only after verified COMPLETED output exists.

    Leaves run_summary.json, telemetry files, deformation/, velocity.h5, and GeoTIFF outputs untouched.
    Never modifies RunConfig hashes or baseline experiment definitions.
    """
    root = Path(run_dir).resolve()
    summary_path = root / "run_summary.json"
    if not summary_path.is_file():
        raise ValueError(f"Cannot prune {root}: missing run_summary.json")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if summary.get("status") != "COMPLETED":
        raise ValueError(
            f"Refusing to prune incomplete/failed run {root} (status={summary.get('status')!r})"
        )

    artifacts = summary.get("deformation_artifacts") or {}
    if not artifacts:
        raise ValueError(f"Refusing to prune {root}: no verified deformation_artifacts recorded")

    missing = [rel for rel in artifacts.values() if not (root / rel).is_file()]
    if missing:
        raise ValueError(f"Refusing to prune {root}: missing verified artifacts {missing}")

    artifact_parents = {(root / rel).resolve() for rel in artifacts.values()}
    removed: list[str] = []
    freed = 0
    for rel in TRANSIENT_SCRATCH_SUBDIRS:
        candidate = (root / rel).resolve()
        if not candidate.exists():
            continue
        # Guard against deleting any directory containing a declared final artifact
        if any(candidate in art.parents or art == candidate for art in artifact_parents):
            continue
        freed += _tree_bytes(candidate)
        removed.append(rel)
        if not dry_run:
            shutil.rmtree(candidate)

    retained = tuple(sorted(str(v) for v in artifacts.values()))
    return ScratchPruneResult(
        run_dir=root,
        dry_run=dry_run,
        removed_paths=tuple(removed),
        freed_bytes=freed,
        retained_outputs=retained,
    )
