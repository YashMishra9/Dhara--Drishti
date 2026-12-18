from __future__ import annotations

import json
from pathlib import Path

import pytest

from dhara_drishti.orchestrator.pruning import prune_completed_scratch


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def test_prune_completed_scratch_retains_verified_outputs_and_blocks_failed(tmp_path: Path) -> None:
    # 1. Refuses FAILED runs
    failed_dir = tmp_path / "failed_run"
    _write_json(
        failed_dir / "run_summary.json",
        {"status": "FAILED", "deformation_artifacts": {"velocity": "deformation/geo_velocity.tif"}},
    )
    (failed_dir / "deformation").mkdir(parents=True, exist_ok=True)
    (failed_dir / "deformation" / "geo_velocity.tif").write_bytes(b"tif")
    (failed_dir / "merged" / "SLC").mkdir(parents=True, exist_ok=True)
    (failed_dir / "merged" / "SLC" / "slc.bin").write_bytes(b"0" * 1024)

    with pytest.raises(ValueError, match="incomplete/failed"):
        prune_completed_scratch(failed_dir)
    assert (failed_dir / "merged" / "SLC" / "slc.bin").exists()

    # 2. Dry-run reports reclaimable bytes without removing files
    ok_dir = tmp_path / "ok_run"
    _write_json(
        ok_dir / "run_summary.json",
        {
            "status": "COMPLETED",
            "deformation_artifacts": {"velocity": "deformation/geo_velocity.tif"},
        },
    )
    (ok_dir / "deformation").mkdir(parents=True, exist_ok=True)
    (ok_dir / "deformation" / "geo_velocity.tif").write_bytes(b"retained-tif")
    for scratch in ("merged/SLC", "geom_reference"):
        p = ok_dir / scratch
        p.mkdir(parents=True, exist_ok=True)
        (p / "blob.dat").write_bytes(b"x" * 2048)

    dry = prune_completed_scratch(ok_dir, dry_run=True)
    assert dry.freed_bytes == 4096
    assert set(dry.removed_paths) == {"merged/SLC", "geom_reference"}
    assert (ok_dir / "merged" / "SLC" / "blob.dat").exists()

    # 3. Execute prune -> transient scratch removed, summary + final GeoTIFF preserved
    real = prune_completed_scratch(ok_dir, dry_run=False)
    assert real.freed_bytes == 4096
    assert not (ok_dir / "merged" / "SLC").exists()
    assert not (ok_dir / "geom_reference").exists()
    assert (ok_dir / "run_summary.json").is_file()
    assert (ok_dir / "deformation" / "geo_velocity.tif").read_bytes() == b"retained-tif"
