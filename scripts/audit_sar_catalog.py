"""Write an ASF burst catalog and observed gaps for a configured track."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from dhara_drishti.acquisition.sentinel1 import query_sar_inventory
from dhara_drishti.config.loader import load_city_config
from dhara_drishti.telemetry.manifest import write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--nominal-days", type=int, default=12)
    args = parser.parse_args()
    city = load_city_config(args.city)
    inventory = query_sar_inventory(city, nominal_days=args.nominal_days)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {"city": asdict(city), **asdict(inventory)}
    write_json(args.output, json.loads(json.dumps(payload, default=str)))


if __name__ == "__main__":
    main()
