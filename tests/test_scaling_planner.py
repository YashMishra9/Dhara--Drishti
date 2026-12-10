"""Unit tests for PH-07 cost-vs-epochs scaling planner (scripts/plan_scaling_curve.py)."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from dhara_drishti.acquisition.manifest import load_input_manifest, verify_inputs
from dhara_drishti.config.loader import load_city_config

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "plan_scaling_curve.py"


def test_plan_scaling_curve_generates_verified_subset_manifests(tmp_path: Path) -> None:
    coreg = tmp_path / "tops_stack"
    slc_dir = coreg / "merged" / "SLC"
    slc_dir.mkdir(parents=True)
    dummy = slc_dir / "stack.slc"
    dummy.write_bytes(b"slc-fixture")

    t0 = date(2021, 1, 3)
    epochs = [
        {
            "epoch_id": (t0 + timedelta(days=12 * i)).strftime("%Y%m%d"),
            "acquisition_date": (t0 + timedelta(days=12 * i)).isoformat(),
            "perp_baseline_m": float(i - 5),
        }
        for i in range(12)
    ]
    staged = tmp_path / "staged_coreg.json"
    staged.write_text(
        json.dumps(
            {
                "mode": "staged_coreg",
                "product_type": "SLC",
                "geometry": "radar",
                "city_id": "delhi_ncr",
                "relative_orbit": 27,
                "direction": "ascending",
                "crs_epsg": 32643,
                "transform": None,
                "coreg_dir": "tops_stack",
                "epochs": epochs,
                "artifacts": [
                    {
                        "path": "tops_stack/merged/SLC/stack.slc",
                        "sha256": sha256(dummy.read_bytes()).hexdigest(),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "scaling_out"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            str(REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml"),
            str(staged),
            str(out_dir),
            "--counts",
            "4",
            "8",
            "12",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    plan = json.loads((out_dir / "scaling_plan.json").read_text(encoding="utf-8"))
    runs = plan["scaling_runs"]
    assert [r["n_epochs"] for r in runs] == [4, 8, 12]
    assert runs[0]["n_pairs"] < runs[1]["n_pairs"] < runs[2]["n_pairs"]

    city = load_city_config(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml")
    for item in runs:
        loaded = load_input_manifest(Path(item["input_manifest"]), city)
        assert len(loaded.epochs) == item["n_epochs"]
        verify_inputs(loaded)
