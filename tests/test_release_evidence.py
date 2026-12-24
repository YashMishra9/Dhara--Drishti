"""Offline regression checks for the evidence bundle and published catalogue."""

import json
from zipfile import ZipFile

import pytest

from scripts.package_release_evidence import FILES, ROOT, checks_for_head, digest, write_bundle


def test_verified_catalogue_matches_published_digests():
    directory = ROOT / "frontend/src/data/verified"
    tags = json.loads((ROOT / "docs/evidence/production/published-sha256.json").read_bytes())
    releases = json.loads((directory / "city_releases.json").read_bytes())
    reviews = json.loads((directory / "release_reviews.json").read_bytes())
    pilot = json.loads((directory / "delhi_b0_raster_meta.json").read_bytes())
    releases[pilot["city_id"]] = {"dataset": "ph04-b0-delhi-v1", "meta": pilot}
    assert set(tags) == {r["dataset"] for r in releases.values()}
    for city, release in releases.items():
        tag, meta = release["dataset"], release["meta"]
        assert meta["city_id"] == city
        for asset in meta["release_assets"] + release.get("supplements", []):
            assert tags[tag][asset["filename"]] == asset["sha256"]
            assert asset["url"].endswith(f"/{tag}/{asset['filename']}")
        if "manifest_sha256" in release:
            assert release["manifest_sha256"] == tags[tag]["map_manifest.json"]
            assert meta["validation_grade"] == "C"
            assert "B1 literature check failed" in reviews[tag]
            assert "No independent WS-C review" in reviews[tag]


def test_bundle_is_deterministic_and_fails_closed(tmp_path):
    files = {name: (ROOT / name).read_bytes() for name in FILES}
    targets = [tmp_path / "one.zip", tmp_path / "two.zip"]
    for path in targets:
        write_bundle(path, files, {"scope": "synthetic bundle test"})
    assert targets[0].read_bytes() == targets[1].read_bytes()
    with ZipFile(targets[0]) as archive:
        for row in archive.read("SHA256SUMS").decode().splitlines():
            sha, name = row.split("  ")
            assert sha == digest(archive.read(name))
    with pytest.raises(FileExistsError):
        write_bundle(targets[0], files, {})
    with pytest.raises(ValueError, match="head"):
        checks_for_head({"headRefOid": "old"}, "new")
    with pytest.raises(ValueError, match="Missing"):
        checks_for_head({"headRefOid": "new", "statusCheckRollup": []}, "new")
    with pytest.raises(ValueError, match="pass"):
        checks_for_head({"headRefOid": "new", "statusCheckRollup": [{"state": "PENDING"}]}, "new")
