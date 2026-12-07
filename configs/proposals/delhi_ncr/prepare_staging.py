"""Verify the proposed Delhi inventory and write a local-only staging plan."""

import argparse
import csv
import json
from datetime import date
from pathlib import Path

from dhara_drishti.acquisition.burst_staging import load_burst_plan
from dhara_drishti.acquisition.manifest import verify_artifacts
from dhara_drishti.config.loader import load_city_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aux_cache", type=Path, help="Existing AUX_CAL and orbits/ cache")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    raw = json.loads((source / "inputs.proposed.json").read_text(encoding="utf-8"))
    city = load_city_config(source / "city.yaml")
    with (source / "catalog_epochs.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    dates = [date.fromisoformat(row["date"]) for row in rows]
    groups = [[row["burst_056011_IW2"], row["burst_056012_IW2"]] for row in rows]
    if len(rows) != 61 or groups != raw["burst_groups"]:
        raise ValueError("Expected the 61 exact paired epochs in the Delhi proposal")
    if any((later - earlier).days != 12 for earlier, later in zip(dates, dates[1:])):
        raise ValueError("Expected a 12-day interval between all proposed epochs")
    pinned_orbits = [(row["orbit_filename"], row["orbit_sha256"]) for row in rows]
    if pinned_orbits != [(item["filename"], item["sha256"]) for item in raw["orbits"]]:
        raise ValueError("Orbit filenames or checksums differ between the plan and inventory")
    for item in [raw["dem"], *raw["dem_sidecars"]]:
        item["path"] = str((source / item["path"]).resolve())
    for key, folder in (("orbits", args.aux_cache / "orbits"), ("aux", args.aux_cache)):
        raw[key] = [
            {"path": str((folder / item["filename"]).resolve()), "sha256": item["sha256"]}
            for item in raw[key]
        ]
    plan = load_burst_plan(raw, args.output, city)
    if list(plan.dates) != dates:
        raise ValueError("Burst sensing dates differ from the epoch inventory")
    verify_artifacts((plan.dem, *plan.dem_sidecars, *plan.orbits, *plan.aux))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    print(
        f"Verified {len(dates)} epochs, {sum(map(len, groups))} bursts, and 65 local auxiliary files"
    )


if __name__ == "__main__":
    main()
