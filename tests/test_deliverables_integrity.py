from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
DOWNLOADS_DIR = REPO / "frontend" / "public" / "downloads"
API_DIR = REPO / "frontend" / "public" / "api" / "v1"


def _sha256_bytes(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test_deliverables_sha256sums_and_lf_bytes() -> None:
    sums_path = DOWNLOADS_DIR / "SHA256SUMS_deliverables.txt"
    sums_bytes = sums_path.read_bytes()
    assert b"\r\n" not in sums_bytes, "SHA256SUMS_deliverables.txt must use LF line endings"

    entries = [
        line.strip().split() for line in sums_bytes.decode("utf-8").splitlines() if line.strip()
    ]
    assert len(entries) == 9

    for expected_sha, rel_path in entries:
        target = DOWNLOADS_DIR / rel_path
        assert target.is_file(), f"Missing listed deliverable: {target}"
        raw = target.read_bytes()
        if not rel_path.endswith(".pdf"):
            assert b"\r\n" not in raw, f"{rel_path} must use LF line endings on disk"
        assert _sha256_bytes(target) == expected_sha, f"Checksum mismatch for {rel_path}"


def test_deliverables_manifest_and_static_api_parity() -> None:
    manifest_path = DOWNLOADS_DIR / "deliverables_manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    assert b"\r\n" not in manifest_bytes
    manifest = json.loads(manifest_bytes.decode("utf-8"))

    assets = [manifest["pdf_brief"], *manifest["csv_exports"], *manifest["configs"]]
    for asset in assets:
        rel = asset["path"].lstrip("/")
        disk_path = REPO / "frontend" / "public" / rel
        assert disk_path.is_file(), f"Missing manifest asset: {rel}"
        assert disk_path.stat().st_size == asset["bytes"], f"Byte mismatch for {rel}"
        assert _sha256_bytes(disk_path) == asset["sha256"], f"Hash mismatch for {rel}"

    for api_rel in ("catalog.json", "experiments.json", "collections/delhi-ncr-b0.json"):
        api_path = API_DIR / api_rel
        raw = api_path.read_bytes()
        assert b"\r\n" not in raw, f"{api_rel} must use LF line endings"
        json.loads(raw.decode("utf-8"))

    collection = json.loads(
        (API_DIR / "collections" / "delhi-ncr-b0.json").read_text(encoding="utf-8")
    )
    assert collection["assets"]["regional_pdf_brief"]["sha256"] == manifest["pdf_brief"]["sha256"]
    assert collection["assets"]["csv_exports"] == manifest["csv_exports"]
    assert collection["assets"]["configs"] == manifest["configs"]

    gate_src = yaml.safe_load(
        (REPO / "configs" / "gates" / "quality_gate.yaml").read_text(encoding="utf-8")
    )
    gate_copy = yaml.safe_load(
        (DOWNLOADS_DIR / "configs" / "quality_gate.yaml").read_text(encoding="utf-8")
    )
    assert gate_copy == gate_src
