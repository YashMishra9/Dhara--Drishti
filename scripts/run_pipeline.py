"""Load a run config, execute the pipeline, and report the summary path."""

import argparse
import json
import logging
import shutil
from dataclasses import replace
from pathlib import Path

from dhara_drishti.acquisition.burst_staging import load_burst_plan
from dhara_drishti.config import RunConfig, load_run_config
from dhara_drishti.config.loader import parse_pipeline_overrides
from dhara_drishti.orchestrator.pruning import prune_completed_scratch
from dhara_drishti.orchestrator.runner import run_single_experiment


def check_staged_b0(config: RunConfig) -> int:
    """Check local pilot plan, epoch checkpoints and disk floor without running stages."""
    plan_file = config.input_manifest
    raw = json.loads(plan_file.read_text(encoding="utf-8"))
    if (
        not isinstance(raw, dict)
        or raw.get("mode") != "asf_tops_stack"
        or config.experiment_id != "B0"
        or config.pipeline.network_strategy != "dense_sbas"
        or config.pipeline.unwrapper == "poisson_dct_synthetic"
    ):
        raise ValueError("Expected a conventional asf_tops_stack B0 configuration")
    staged = raw.get("staged_safe_dir")
    if not isinstance(staged, str) or not staged.strip():
        raise ValueError("Set staged_safe_dir in the local input manifest")
    root = (plan_file.parent / staged).resolve()
    plan = load_burst_plan(raw, plan_file, config.city)
    for day, group in zip(plan.dates, plan.groups):
        epoch = root / day.isoformat()
        receipt = json.loads((epoch / "checkpoint.json").read_text(encoding="utf-8"))
        safes = list(epoch.glob("*.SAFE"))
        if (
            receipt["granules"] != list(group)
            or len(safes) != 1
            or safes[0].is_symlink()
            or not (safes[0] / "manifest.safe").is_file()
        ):
            raise ValueError(f"Staged SAFE checkpoint does not match {day}")
    output = config.output_dir.resolve()
    disk_path = next(path for path in (output, *output.parents) if path.is_dir())
    for path in (root, disk_path):
        if shutil.disk_usage(path).free < plan.min_free_bytes:
            raise ValueError(f"Free space below min_free_bytes on {path}")
    return len(plan.dates)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("--force-cold-cache", action="store_true")
    parser.add_argument("--input-manifest", type=Path)
    parser.add_argument("--output-dir", type=Path, help="Override base output directory")
    parser.add_argument(
        "--check-staged", action="store_true", help="Inspect staged B0 metadata only"
    )
    parser.add_argument(
        "--prune-scratch",
        action="store_true",
        help="REC-3.6 opt-in cleanup of bulky transient ISCE2 scratch after COMPLETED verification",
    )
    parser.add_argument(
        "--set", dest="overrides", action="append", default=[], metavar="FIELD=VALUE"
    )
    parser.add_argument("--job-input-sha256")
    parser.add_argument("--job-config-hash")
    parser.add_argument("--resume-unwrap", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        overrides = parse_pipeline_overrides(args.overrides)
        config = load_run_config(
            args.city, args.experiment, overrides=overrides, input_manifest=args.input_manifest
        )
        if args.output_dir is not None:
            config = replace(config, output_dir=args.output_dir.resolve())
        if args.check_staged:
            count = check_staged_b0(config)
            print(f"Staged B0 metadata check passed for {count} epochs")
            return 0
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    if args.job_config_hash and args.job_config_hash != config.config_hash:
        parser.error("Job configuration changed since preflight")
    result = run_single_experiment(
        config,
        args.force_cold_cache,
        job_input_sha256=args.job_input_sha256,
        resume_unwrap=args.resume_unwrap,
    )
    if args.prune_scratch and result.status == "COMPLETED":
        pruned = prune_completed_scratch(result.run_summary_path.parent)
        logging.info(
            "Pruned %d scratch subtrees (%.3f GB freed); retained %d artifacts",
            len(pruned.removed_paths),
            pruned.freed_bytes / 1e9,
            len(pruned.retained_outputs),
        )
    print(result.run_summary_path)
    return 0 if result.status == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
