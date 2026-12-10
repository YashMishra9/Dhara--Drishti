"""Expand and optionally execute a MOD-07 D3 budget sweep configuration."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

import yaml

from dhara_drishti.config import load_run_config, load_sweep_config
from dhara_drishti.config.loader import parse_pipeline_overrides
from dhara_drishti.orchestrator.sweep import (
    SweepValidationError,
    build_sweep_configs,
    run_budget_sweep,
    write_sweep_manifest,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GATE_YAML = REPO_ROOT / "configs" / "gates" / "quality_gate.yaml"


def _read_gate_status(gate_path: Path) -> str:
    if not gate_path.is_file():
        raise FileNotFoundError(f"Quality gate config not found: {gate_path}")
    data: Any = yaml.safe_load(gate_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("status"), str):
        raise ValueError(f"Invalid quality gate config structure in {gate_path}")
    return str(data["status"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path, help="Path to city YAML configuration")
    parser.add_argument(
        "experiment", type=Path, help="Path to baseline experiment YAML configuration"
    )
    parser.add_argument("sweep", type=Path, help="Path to MOD-07 sweep YAML configuration")
    parser.add_argument("--input-manifest", type=Path, help="Override input manifest JSON path")
    parser.add_argument(
        "--gate",
        type=Path,
        default=DEFAULT_GATE_YAML,
        help="Path to quality_gate.yaml (must be LOCKED before live execution)",
    )
    parser.add_argument(
        "--manifest-out",
        type=Path,
        help="Output path for sweep_manifest.json (defaults under config.output_dir)",
    )
    parser.add_argument(
        "--plan-only",
        action="store_true",
        help="Validate configs, expand variants, and write PLANNED sweep_manifest.json without running",
    )
    parser.add_argument("--force-cold-cache", action="store_true")
    parser.add_argument(
        "--set", dest="overrides", action="append", default=[], metavar="FIELD=VALUE"
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        overrides = parse_pipeline_overrides(args.overrides)
        base_config = load_run_config(
            args.city, args.experiment, overrides=overrides, input_manifest=args.input_manifest
        )
        sweep_config = load_sweep_config(args.sweep)
        planned_configs = build_sweep_configs(base_config, sweep_config)
        gate_status = _read_gate_status(args.gate)
    except (OSError, KeyError, TypeError, ValueError, SweepValidationError) as exc:
        parser.error(str(exc))

    manifest_out = (
        args.manifest_out
        if args.manifest_out is not None
        else (
            base_config.output_dir
            / base_config.city.city_id
            / "sweeps"
            / f"{sweep_config.experiment_prefix.lower()}_sweep_manifest.json"
        )
    )

    if args.plan_only:
        out = write_sweep_manifest(planned_configs, manifest_out)
        print(f"Planned {len(planned_configs)} sweep variants (gate={gate_status}): {out}")
        return 0

    if gate_status != "LOCKED":
        parser.error(
            f"Quality gate {args.gate} has status={gate_status!r} (DEC-12). "
            "Lock quality_gate.yaml after PH-04 B0 evaluation before running live sweeps, "
            "or pass --plan-only to emit PLANNED manifests."
        )

    results = run_budget_sweep(base_config, sweep_config, force_cold_cache=args.force_cold_cache)
    out = write_sweep_manifest(planned_configs, manifest_out, results=results)
    failed = sum(1 for r in results if getattr(r, "status", None) != "COMPLETED")
    print(f"Executed {len(results)} sweep runs ({failed} non-completed): {out}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
