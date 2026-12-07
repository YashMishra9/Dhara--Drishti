"""Stage two burst pairs and exercise CPU topsStack co-registration for PH-02."""

import argparse
import json
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from dhara_drishti.acquisition.aux_data import RemoteAuxiliary
from dhara_drishti.acquisition.burst_staging import load_burst_plan, stage_bursts
from dhara_drishti.acquisition.manifest import Artifact, verify_artifacts
from dhara_drishti.config.loader import load_city_config
from dhara_drishti.preprocessing.tops_stack import run_tops_stack
from dhara_drishti.telemetry.manifest import hardware_snapshot, write_json, write_telemetry
from dhara_drishti.telemetry.profiler import CostLedger, profile_stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path)
    parser.add_argument("plan", type=Path, help="Candidate input plan with at least three epochs")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--orbit-dir", type=Path, required=True)
    parser.add_argument("--calibration-dir", type=Path, required=True)
    parser.add_argument("--check-inputs", action="store_true")
    args = parser.parse_args()

    city = load_city_config(args.city)
    raw = json.loads(args.plan.read_text(encoding="utf-8"))
    plan = load_burst_plan(raw, args.plan, city)
    if any(len(group) != 2 for group in plan.groups[:2]):
        parser.error("The first two epochs must contain two adjacent bursts each")
    dates = plan.dates[:2]
    orbits = []
    for day in dates:
        stamp = day.strftime("%Y%m%d")
        matching = [
            item
            for item in plan.orbits
            if "_V" in item.path.name
            and (coverage := item.path.stem.split("_V")[-1].split("_"))[0][:8]
            < stamp
            < coverage[-1][:8]
        ]
        if len(matching) != 1:
            parser.error(f"Expected exactly one precise orbit covering all of {day}")
        (orbit,) = matching
        orbits.append(Artifact((args.orbit_dir / orbit.path.name).resolve(), orbit.sha256))
    aux = tuple(
        Artifact((args.calibration_dir / item.path.name).resolve(), item.sha256)
        if isinstance(item, RemoteAuxiliary)
        else item
        for item in plan.aux
    )
    plan = replace(plan, groups=plan.groups[:2], dates=dates, orbits=tuple(orbits), aux=aux)
    city = replace(city, start_date=dates[0], end_date=dates[-1])
    verify_artifacts((plan.dem, *plan.dem_sidecars, *plan.orbits, *plan.aux))
    print("Verified checksum-pinned auxiliary inputs for:", *(str(day) for day in dates))
    if args.check_inputs:
        return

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
        scratch_dirs=(attempt / "tops",),
    )
    write_json(attempt / "smoke_inputs.json", provenance)
    print(f"PH-02 smoke evidence directory: {attempt}", flush=True)
    try:
        staged = stage_bursts(plan, city, workspace / "safe", ledger)
        with profile_stage("tops_stack", attempt, ledger, module_id="MOD-04"):
            epochs = run_tops_stack(staged.plan, city, staged.safe_root, attempt / "tops")
        write_json(
            attempt / "coreg_epochs.json",
            [
                {**asdict(epoch), "acquisition_date": epoch.acquisition_date.isoformat()}
                for epoch in epochs
            ],
        )
    finally:
        write_telemetry(attempt, ledger)


if __name__ == "__main__":
    main()
