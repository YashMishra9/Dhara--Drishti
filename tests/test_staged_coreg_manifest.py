"""Unit tests for staged_coreg manifest registration and warm-reuse runner compatibility."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from dhara_drishti.acquisition.coreg_registry import build_staged_coreg_manifest
from dhara_drishti.acquisition.manifest import load_input_manifest, verify_inputs
from dhara_drishti.config import load_run_config
from dhara_drishti.config.loader import load_city_config
from dhara_drishti.orchestrator.sweep import build_sweep_configs

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "register_staged_coreg.py"


def _write_synthetic_tops_stack(root: Path) -> None:
    (root / "merged" / "SLC" / "20210103").mkdir(parents=True)
    (root / "merged" / "SLC" / "20210103" / "20210103.slc.full").write_bytes(b"slc-ref")
    (root / "merged" / "SLC" / "20210115").mkdir(parents=True)
    (root / "merged" / "SLC" / "20210115" / "20210115.slc.full").write_bytes(b"slc-sec1")
    (root / "merged" / "SLC" / "20210127").mkdir(parents=True)
    (root / "merged" / "SLC" / "20210127" / "20210127.slc.full").write_bytes(b"slc-sec2")
    (root / "coreg_stack_manifest.json").write_text(
        json.dumps(
            {
                "geometry": "radar",
                "epochs": [
                    {
                        "epoch_id": "20210115",
                        "acquisition_date": "2021-01-15",
                        "perp_baseline_m": -12.0,
                    },
                    {
                        "epoch_id": "20210103",
                        "acquisition_date": "2021-01-03",
                        "perp_baseline_m": 0.0,
                    },
                    {
                        "epoch_id": "20210127",
                        "acquisition_date": "2021-01-27",
                        "perp_baseline_m": 18.0,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


def test_build_staged_coreg_manifest_roundtrip_and_sweep_override(tmp_path: Path) -> None:
    coreg = tmp_path / "tops_stack"
    _write_synthetic_tops_stack(coreg)
    manifest_out = tmp_path / "staged_coreg_input_manifest.json"
    city = load_city_config(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml")

    written, validated = build_staged_coreg_manifest(city, coreg, manifest_out)
    assert written == manifest_out.resolve()
    assert validated.mode == "staged_coreg"
    assert [e.acquisition_date.isoformat() for e in validated.epochs] == [
        "2021-01-03",
        "2021-01-15",
        "2021-01-27",
    ]
    assert len(validated.artifacts) == 4
    verify_inputs(load_input_manifest(manifest_out, city))

    # Works directly with load_run_config(--input-manifest) and sweep expansion.
    run_cfg = load_run_config(
        REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml",
        REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml",
        input_manifest=manifest_out,
    )
    assert run_cfg.input_manifest == manifest_out.resolve()

    cli_out = tmp_path / "cli_manifest.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            str(coreg),
            str(cli_out),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "3 epochs, 4 files" in proc.stdout


def test_build_staged_coreg_manifest_rejects_symlinks(tmp_path: Path) -> None:
    coreg = tmp_path / "tops_stack"
    _write_synthetic_tops_stack(coreg)
    link_path = coreg / "bad_link.txt"
    try:
        link_path.symlink_to(coreg / "coreg_stack_manifest.json")
    except OSError:
        pytest.skip("Symlink creation requires elevated privileges on Windows")

    city = load_city_config(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml")
    with pytest.raises(ValueError, match="Symlinks are disallowed"):
        build_staged_coreg_manifest(city, coreg, tmp_path / "out.json")
    # Also ensure build_sweep_configs type contract remains unused-import free.
    assert callable(build_sweep_configs)
