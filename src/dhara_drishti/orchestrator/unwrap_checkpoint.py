"""Non-pickle checkpoint for the bounded synthetic MOD-05 -> MOD-06 handoff."""

import json
from pathlib import Path

import numpy as np

from dhara_drishti.acquisition.manifest import sha256_file

FIELDS = ("unwrapped_phase_rad", "coherence", "connected_components", "valid_mask")


def checkpoint_stack(root: Path, stack, config_hash: str, input_hash: str):
    temp = root / "unwrap.partial"
    with temp.open("xb") as stream:
        np.savez(stream, **{key: getattr(stack, key) for key in FIELDS})
    target = root / "unwrap.npz"
    temp.replace(target)
    receipt = {
        "version": 1,
        "config_hash": config_hash,
        "input_sha256": input_hash,
        "sha256": sha256_file(target),
        "pair_ids": list(stack.pair_ids),
    }
    partial = root / "checkpoint.partial"
    partial.write_text(json.dumps(receipt), encoding="utf8")
    partial.replace(root / "checkpoint.json")


def verify_checkpoint(root: Path, config_hash: str, input_hash: str):
    receipt = json.loads((root / "checkpoint.json").read_text(encoding="utf8"))
    arrays = root / "unwrap.npz"
    if (
        receipt["version"] != 1
        or receipt["config_hash"] != config_hash
        or receipt["input_sha256"] != input_hash
        or arrays.is_symlink()
        or arrays.stat().st_size > 64 * 1024**2
        or sha256_file(arrays) != receipt["sha256"]
    ):
        raise ValueError("Checkpoint identity or digest mismatch")
    return receipt


def restore_stack(root, config, network, input_hash):
    from dhara_drishti.interferometry.unwrap import UnwrappedStackManifest

    receipt = verify_checkpoint(root, config.config_hash, input_hash)
    pairs = tuple(edge.pair_id for edge in network.edges)
    if list(pairs) != receipt["pair_ids"]:
        raise ValueError("Checkpoint pair network mismatch")
    with np.load(root / "unwrap.npz", allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in FIELDS}
    shape = (len(pairs), *arrays["valid_mask"].shape)
    if len(shape) != 3 or any(arrays[key].shape != shape for key in FIELDS[:-1]):
        raise ValueError("Invalid checkpoint grid")
    return UnwrappedStackManifest(
        pair_ids=pairs,
        epochs=network.epochs,
        network=network,
        unwrapper_backend=config.pipeline.unwrapper,
        crs_epsg=config.city.utm_epsg,
        transform=tuple(json.loads(config.input_manifest.read_text(encoding="utf8"))["transform"]),
        metadata={
            "mode": "synthetic_cpu",
            "multilook_looks": config.pipeline.multilook_looks,
            "pre_unwrap_coherence_min": config.pipeline.pre_unwrap_coherence_min,
        },
        **arrays,
    )
