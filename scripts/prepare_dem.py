"""Discover GLO-30 tile keys or prepare an ISCE DEM from pinned inputs."""

import argparse
from pathlib import Path

from dhara_drishti.acquisition.dem import GEOID, dem_window, discover_glo30_tiles, prepare_glo30_dem
from dhara_drishti.config.loader import load_city_config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path)
    parser.add_argument("--bounds", nargs=4, type=float, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    parser.add_argument(
        "--list-tiles", action="store_true", help="Print required source keys offline"
    )
    parser.add_argument("--sources", type=Path, help="Manifest with checksum-pinned dem_sources")
    parser.add_argument("--cache", type=Path, help="Directory for the raw source files")
    parser.add_argument("--output", type=Path, help="New directory for the validated DEM bundle")
    parser.add_argument(
        "--fetch", action="store_true", help="Fetch missing checksum-pinned sources"
    )
    args = parser.parse_args()
    if args.list_tiles and args.fetch:
        parser.error("--list-tiles is an offline operation")
    if not args.list_tiles and not (args.sources and args.cache and args.output):
        parser.error("Preparation requires --sources, --cache and --output")
    try:
        city = load_city_config(args.city)
        if args.list_tiles:
            bounds = dem_window(city.aoi_bounds, args.bounds)
            print("\n".join((*discover_glo30_tiles(bounds), GEOID)))
        else:
            print(
                prepare_glo30_dem(
                    city, args.bounds, args.sources, args.cache, args.output, fetch=args.fetch
                )
            )
    except (ImportError, OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
