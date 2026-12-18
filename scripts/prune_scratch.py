"""REC-3.6 CLI helper to safely prune completed run scratch subtrees while retaining final outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dhara_drishti.orchestrator.pruning import prune_completed_scratch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "run_dir", type=Path, help="Completed run output directory containing run_summary.json"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Report reclaimable bytes without deleting"
    )
    args = parser.parse_args()
    result = prune_completed_scratch(args.run_dir, dry_run=args.dry_run)
    print(
        json.dumps(
            {
                "run_dir": str(result.run_dir),
                "dry_run": result.dry_run,
                "freed_gb": round(result.freed_bytes / 1e9, 4),
                "removed_paths": list(result.removed_paths),
                "retained_outputs": list(result.retained_outputs),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
