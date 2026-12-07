"""Resolve an ASF precise orbit URL for a full Sentinel-1 IW SLC scene."""

import argparse
import json

from dhara_drishti.acquisition.aux_data import discover_precise_asf_orbit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene_id")
    args = parser.parse_args()
    try:
        source = discover_precise_asf_orbit(args.scene_id)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(source, indent=2))


if __name__ == "__main__":
    main()
