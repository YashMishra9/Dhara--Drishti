"""Expand and optionally execute a MOD-07 D3 budget sweep configuration."""

from __future__ import annotations

import argparse
import logging
from dataclasses import replace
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
        "--output-dir",
        type=Path,
        help="Override base output directory for sweep runs and default manifest location",
    )
    parser.add_argument(
        "--experiments",
        help="Optional comma-separated experiment IDs to execute (e.g. D3-004 or D3-001,D3-002)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip sweep variants that already have a COMPLETED run_summary.json under --output-dir",
    )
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
        if args.output_dir is not None:
            base_config = replace(base_config, output_dir=args.output_dir.resolve())
        sweep_config = load_sweep_config(args.sweep)
        planned_configs = build_sweep_configs(base_config, sweep_config)
        selected_ids = (
            [item.strip() for item in args.experiments.split(",") if item.strip()]
            if args.experiments
            else None
        )
        if selected_ids:
            planned_by_id = {cfg.experiment_id for cfg in planned_configs}
            unknown = sorted(set(selected_ids) - planned_by_id)
            if unknown:
                raise SweepValidationError(
                    f"Unknown sweep experiment ID(s): {unknown}. Available: {sorted(planned_by_id)}"
                )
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

    results = run_budget_sweep(
        base_config,
        sweep_config,
        force_cold_cache=args.force_cold_cache,
        experiment_ids=selected_ids,
        resume=args.resume,
    )
    out = write_sweep_manifest(
        planned_configs,
        manifest_out,
        results=results,
        merge_existing=bool(selected_ids or args.resume),
    )
    failed = sum(1 for r in results if getattr(r, "status", None) != "COMPLETED")
    print(f"Executed {len(results)} sweep runs ({failed} non-completed): {out}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
