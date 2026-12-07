"""Load a run config, execute the pipeline, and report the summary path."""

import argparse
import logging
from pathlib import Path

from dhara_drishti.config import ConfigValidationError, load_run_config
from dhara_drishti.config.loader import parse_pipeline_overrides
from dhara_drishti.orchestrator.runner import run_single_experiment


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("--force-cold-cache", action="store_true")
    parser.add_argument(
        "--set", dest="overrides", action="append", default=[], metavar="FIELD=VALUE"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        overrides = parse_pipeline_overrides(args.overrides)
        config = load_run_config(args.city, args.experiment, overrides=overrides)
    except ConfigValidationError as exc:
        parser.error(str(exc))
    result = run_single_experiment(config, args.force_cold_cache)
    print(result.run_summary_path)
    return 0 if result.status == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
