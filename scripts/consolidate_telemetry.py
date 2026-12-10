"""Consolidate multi-stage MOD-02 telemetry directories into one unified ledger."""

from __future__ import annotations

import argparse
import json
from hashlib import sha256
from pathlib import Path

from dhara_drishti.telemetry.manifest import consolidate_stage_telemetry


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", type=Path, help="Output directory for consolidated ledger")
    parser.add_argument(
        "stage_dirs",
        type=Path,
        nargs="+",
        help="Ordered stage telemetry directories containing stage_metrics.json",
    )
    parser.add_argument("--run-id", required=True, help="Consolidated run identifier")
    parser.add_argument(
        "--config-hash",
        default=None,
        help="Optional configuration SHA-256 hex digest (auto-derived if omitted)",
    )
    parser.add_argument(
        "--cache-state",
        default="cold",
        choices=("cold", "warm_coreg"),
        help="Run cache state label",
    )
    parser.add_argument(
        "--verified-coreg-source",
        default=None,
        help="Verified staged_coreg directory when cache-state=warm_coreg",
    )
    args = parser.parse_args()

    cfg_hash = (
        args.config_hash
        or sha256(
            json.dumps(
                {
                    "run_id": args.run_id,
                    "stage_dirs": [p.name for p in args.stage_dirs],
                },
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
    )

    try:
        summary = consolidate_stage_telemetry(
            args.stage_dirs,
            args.out_dir,
            run_id=args.run_id,
            config_hash=cfg_hash,
            cache_state=args.cache_state,
            verified_coreg_source=args.verified_coreg_source,
        )
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))

    ledger = summary["ledger"]
    print(
        f"Consolidated {summary['stage_dirs_count']} stage dirs -> {args.out_dir} "
        f"(compute={ledger['compute_wall_sec']:.1f}s, "
        f"download={ledger['download_time_sec']}, "
        f"peak_rss_gb={ledger['peak_rss_gb']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
