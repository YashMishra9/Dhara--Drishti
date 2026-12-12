"""CLI entrypoint to inspect workstream module readiness and verify INT-1..INT-3 checkpoints."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

from dhara_drishti.integration.checkpoints import (
    inspect_workstream_availability,
    verify_int1_staging,
    verify_int2_baseline,
    verify_int3_sweeps_and_gates,
)


def _load_eval_records(eval_json_path: Path) -> list[Any]:
    payload = json.loads(Path(eval_json_path).read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "runs" in payload:
        runs = payload["runs"]
        if not isinstance(runs, list):
            raise ValueError(f"Expected 'runs' list in {eval_json_path}")
        return runs
    if isinstance(payload, list):
        return payload
    raise ValueError(f"Unsupported eval JSON format in {eval_json_path}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--city-config",
        type=Path,
        default=None,
        help="Optional city YAML to verify INT-1 config loading and hash",
    )
    parser.add_argument(
        "--experiment-config",
        type=Path,
        default=None,
        help="Optional experiment YAML to verify INT-1 alongside --city-config",
    )
    parser.add_argument(
        "--eval-json",
        type=Path,
        default=None,
        help="Optional MOD-08 gate_verdict.json or runs list JSON to verify INT-3",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Optional output directory for rendered INT-3 figure and report",
    )
    parser.add_argument(
        "--report-out",
        type=Path,
        default=None,
        help="Optional explicit JSON path to write the consolidated report",
    )
    args = parser.parse_args(argv)

    eval_records = _load_eval_records(args.eval_json) if args.eval_json is not None else None
    fig_path: Path | None = None
    if eval_records is not None and args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        fig_path = args.out_dir / "int3_cost_quality.png"

    rep1 = verify_int1_staging(
        city_config_path=args.city_config,
        experiment_config_path=args.experiment_config,
    )
    rep2 = verify_int2_baseline()
    rep3 = verify_int3_sweeps_and_gates(
        eval_results=eval_records,
        figure_out_path=fig_path,
    )

    payload = {
        "module_availability": inspect_workstream_availability(),
        "int1": rep1.to_dict(),
        "int2": rep2.to_dict(),
        "int3": rep3.to_dict(),
    }
    encoded = json.dumps(payload, indent=2)
    report_target = args.report_out or (
        (args.out_dir / "integration_report.json") if args.out_dir is not None else None
    )
    if report_target is not None:
        report_target.parent.mkdir(parents=True, exist_ok=True)
        report_target.write_text(encoded + "\n", encoding="utf-8")

    print(encoded)
    has_failure = any(rep.status == "FAILED" for rep in (rep1, rep2, rep3))
    return 1 if has_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
