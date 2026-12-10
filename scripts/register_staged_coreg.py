"""Generate and validate a MOD-03 `staged_coreg` input manifest from an ISCE coreg stack."""

from __future__ import annotations

import argparse
from pathlib import Path

from dhara_drishti.acquisition.coreg_registry import build_staged_coreg_manifest
from dhara_drishti.config.loader import load_city_config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path, help="Path to city YAML configuration")
    parser.add_argument("coreg_dir", type=Path, help="Path to pre-coregistered tops_stack dir")
    parser.add_argument("manifest_out", type=Path, help="Output staged_coreg JSON manifest path")
    parser.add_argument(
        "--coreg-manifest",
        type=Path,
        default=None,
        help="Optional coreg_stack_manifest.json path (defaults to <coreg_dir>/coreg_stack_manifest.json)",
    )
    args = parser.parse_args()

    try:
        city = load_city_config(args.city)
        out_path, manifest = build_staged_coreg_manifest(
            city,
            args.coreg_dir,
            args.manifest_out,
            coreg_manifest=args.coreg_manifest,
        )
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))

    print(
        f"Registered staged_coreg manifest: {out_path} "
        f"({len(manifest.epochs)} epochs, {len(manifest.artifacts)} files)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
