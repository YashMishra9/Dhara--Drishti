"""Stage and verify an approved ASF burst plan without running SAR preprocessing."""

import argparse
import json
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from dhara_drishti.acquisition.burst_staging import load_burst_plan, stage_bursts
from dhara_drishti.config.loader import load_city_config
from dhara_drishti.telemetry.manifest import hardware_snapshot, write_json, write_telemetry
from dhara_drishti.telemetry.profiler import CostLedger


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path, help="Approved city YAML or JSON")
    parser.add_argument("plan", type=Path, help="Approved asf_tops_stack input JSON")
    parser.add_argument(
        "workspace", type=Path, help="Staging workspace, reused to resume verified epochs"
    )
    args = parser.parse_args(argv)
    try:
        city = load_city_config(args.city)
        raw = json.loads(args.plan.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.get("mode") != "asf_tops_stack":
            raise ValueError("Expected an asf_tops_stack input plan")
        plan = load_burst_plan(raw, args.plan, city)
    except (OSError, TypeError, ValueError, KeyError) as exc:
        parser.error(str(exc))

    workspace = args.workspace.resolve()
    attempt = workspace / "attempts" / uuid4().hex
    attempt.mkdir(parents=True)
    provenance = json.loads(json.dumps({"city": asdict(city), "plan": asdict(plan)}, default=str))
    config_hash = sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    ledger = CostLedger(
        attempt.name,
        config_hash,
        hardware_snapshot(attempt),
        event_path=attempt / "stage_events.jsonl",
        raw_dir=workspace / "safe",
        scratch_dirs=(),
    )
    write_json(attempt / "stage_plan.json", provenance)
    summary = {"run_id": ledger.run_id, "config_hash": config_hash}
    try:
        staged = stage_bursts(plan, city, workspace / "safe", ledger)
    except (OSError, RuntimeError, ValueError) as exc:
        summary.update(status="FAILED", error=str(exc))
    else:
        summary.update(status="COMPLETED", acquisition_manifest=str(staged.manifest_path))
    write_telemetry(attempt, ledger)
    report = attempt / "run_summary.json"
    write_json(report, summary)
    print(report)
    return int(summary["status"] == "FAILED")


if __name__ == "__main__":
    raise SystemExit(main())
