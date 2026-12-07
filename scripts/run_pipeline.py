"""Load a run config, execute the pipeline, and report the summary path."""

import argparse
import logging
from pathlib import Path

from dhara_drishti.config import load_run_config
from dhara_drishti.orchestrator.runner import run_single_experiment


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("--force-cold-cache", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    config = load_run_config(args.city, args.experiment)
    result = run_single_experiment(config, args.force_cold_cache)
    print(result.run_summary_path)
    return 0 if result.status == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
