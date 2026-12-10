"""Generate PH-07 cost-vs-epoch scaling manifests from a verified staged_coreg manifest."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Literal

from dhara_drishti.acquisition.manifest import Epoch, load_input_manifest
from dhara_drishti.config import compute_config_hash, load_run_config
from dhara_drishti.config.loader import load_city_config
from dhara_drishti.interferometry.network import EpochMeta, build_pair_network


def _portable_rel(target: Path, base_dir: Path) -> str:
    resolved_target = target.resolve()
    resolved_base = base_dir.resolve()
    try:
        return Path(os.path.relpath(resolved_target, resolved_base)).as_posix()
    except ValueError:
        return resolved_target.as_posix()


def _select_epochs(
    epochs: tuple[Epoch, ...],
    count: int,
    strategy: Literal["contiguous_prefix", "uniform_subsample"],
) -> tuple[Epoch, ...]:
    if count < 3 or count > len(epochs):
        raise ValueError(f"Requested epoch count {count} must be between 3 and {len(epochs)}.")
    if count == len(epochs):
        return epochs
    if strategy == "contiguous_prefix":
        return epochs[:count]
    # Uniform spacing across full span keeping first and last epochs anchored cleanly.
    chosen = [epochs[round(i * (len(epochs) - 1) / (count - 1))] for i in range(count)]
    deduped = tuple(dict.fromkeys(chosen))
    if len(deduped) != count:
        raise ValueError(f"Uniform subsampling produced duplicate indices for count={count}.")
    return deduped


def build_scaling_manifests(
    city_yaml: Path,
    experiment_yaml: Path,
    staged_manifest_path: Path,
    out_dir: Path,
    *,
    counts: tuple[int, ...] = (15, 30, 45, 61),
    strategy: Literal["contiguous_prefix", "uniform_subsample"] = "contiguous_prefix",
) -> Path:
    """Create validated subset staged_coreg manifests and network edge counts for PH-07 scaling."""
    city = load_city_config(city_yaml)
    source = load_input_manifest(staged_manifest_path, city)
    if source.mode != "staged_coreg" or source.coreg_dir is None:
        raise ValueError(f"Expected staged_coreg input manifest, got mode={source.mode!r}.")

    target_dir = Path(out_dir).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    coreg_rel = _portable_rel(source.coreg_dir, target_dir)
    artifacts_payload = [
        {"path": _portable_rel(item.path, target_dir), "sha256": item.sha256}
        for item in source.artifacts
    ]

    entries: list[dict[str, Any]] = []
    for n_epochs in sorted(set(counts)):
        subset = _select_epochs(source.epochs, n_epochs, strategy)
        manifest_path = target_dir / f"scaling_n{n_epochs:02d}_input_manifest.json"
        payload: dict[str, Any] = {
            "mode": "staged_coreg",
            "product_type": "SLC",
            "geometry": "radar",
            "city_id": city.city_id,
            "relative_orbit": int(city.relative_orbit),
            "direction": city.direction,
            "crs_epsg": int(city.utm_epsg),
            "transform": None,
            "coreg_dir": coreg_rel,
            "epochs": [
                {
                    "epoch_id": ep.epoch_id,
                    "acquisition_date": ep.acquisition_date.isoformat(),
                    "perp_baseline_m": float(ep.perp_baseline_m),
                }
                for ep in subset
            ],
            "artifacts": artifacts_payload,
        }
        manifest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        load_input_manifest(manifest_path, city, raw=payload)

        run_cfg = load_run_config(city_yaml, experiment_yaml, input_manifest=manifest_path)
        net = build_pair_network(
            [EpochMeta(ep.epoch_id, ep.acquisition_date, ep.perp_baseline_m) for ep in subset],
            run_cfg.pipeline,
        )
        entries.append(
            {
                "n_epochs": n_epochs,
                "n_pairs": len(net.edges),
                "start_date": subset[0].acquisition_date.isoformat(),
                "end_date": subset[-1].acquisition_date.isoformat(),
                "strategy": strategy,
                "config_hash": compute_config_hash(run_cfg),
                "input_manifest": str(manifest_path),
            }
        )

    plan_path = target_dir / "scaling_plan.json"
    plan_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "phase": "PH-07",
                "city_id": city.city_id,
                "experiment_id": load_run_config(city_yaml, experiment_yaml).experiment_id,
                "source_manifest": str(Path(staged_manifest_path).resolve()),
                "scaling_runs": entries,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return plan_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city", type=Path, help="Path to city YAML config")
    parser.add_argument("experiment", type=Path, help="Path to experiment YAML config")
    parser.add_argument(
        "staged_manifest", type=Path, help="Path to full staged_coreg input manifest JSON"
    )
    parser.add_argument("out_dir", type=Path, help="Output directory for scaling manifests")
    parser.add_argument(
        "--counts",
        type=int,
        nargs="+",
        default=[15, 30, 45, 61],
        help="Epoch subset counts (default: 15 30 45 61)",
    )
    parser.add_argument(
        "--strategy",
        choices=("contiguous_prefix", "uniform_subsample"),
        default="contiguous_prefix",
        help="Epoch subsetting strategy (default: contiguous_prefix)",
    )
    args = parser.parse_args()

    try:
        plan_path = build_scaling_manifests(
            args.city,
            args.experiment,
            args.staged_manifest,
            args.out_dir,
            counts=tuple(args.counts),
            strategy=args.strategy,
        )
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))

    data = json.loads(plan_path.read_text(encoding="utf-8"))
    summary = ", ".join(f"N={r['n_epochs']}->{r['n_pairs']}p" for r in data["scaling_runs"])
    print(f"Planned PH-07 scaling curve ({summary}): {plan_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
