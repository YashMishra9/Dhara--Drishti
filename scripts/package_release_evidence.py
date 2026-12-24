"""Bundle pinned release records and selected successful CI evidence, never raw logs or rasters."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
REPO = "YashMishra9/Dhara--Drishti"
FILES = (
    "docs/RELEASE_ACCEPTANCE.md",
    "docs/HOSTED_ACCEPTANCE.md",
    "docs/evidence/production/published-sha256.json",
    "docs/PROCESSING_ACCEPTANCE.md",
    "docs/PROD05_MULTICITY.md",
    "docs/DEPLOYMENT_AND_API.md",
    "docs/evidence/ph08/DEL06_3CITY_TRANSFER_REPORT.md",
    "docs/evidence/ph08/kolkata/kolkata_prod06_slc_crop_manifest.json",
    "ops/README.md",
    "ops/compose.yml",
    "ops/endurance.py",
    "scripts/check_job_receipt.py",
    "scripts/check_prod06_crop.py",
    "frontend/public/downloads/SHA256SUMS_deliverables.txt",
    "frontend/src/data/verified/city_releases.json",
    "frontend/src/data/verified/delhi_b0_raster_meta.json",
    "frontend/src/data/verified/release_reviews.json",
)


def run(*cmd):
    return subprocess.check_output(cmd, cwd=ROOT, timeout=120)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_bundle(target, files, receipt):
    content = {
        **files,
        "acceptance.json": (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode(),
    }
    content["SHA256SUMS"] = "".join(
        f"{digest(data)}  {name}\n" for name, data in sorted(content.items())
    ).encode()
    with ZipFile(target, "x") as archive:
        for name, data in sorted(content.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    with ZipFile(target) as archive:
        if any(archive.read(name) != data for name, data in content.items()):
            raise ValueError("Bundle verification failed")


def checks_for_head(pr, revision):
    if pr["headRefOid"] != revision:
        raise ValueError("Checkout must match the PR head")
    checks = {}
    for check in pr["statusCheckRollup"]:
        if (check.get("conclusion") or check.get("state")) != "SUCCESS":
            raise ValueError("Wait for all PR checks to pass")
        name = check.get("name") or check["context"]
        url = check.get("detailsUrl") or check.get("targetUrl")
        checks[name] = url
    required = {
        "arm-staging",
        "recovery",
        "frontend",
        "pytest (ubuntu-latest)",
        "pytest (windows-latest)",
        "conda-environment",
        "Vercel",
    }
    if required - checks.keys():
        raise ValueError("Missing acceptance checks")
    return checks


def summarize(log):
    # Only allow known measurement fields and numeric counters into the archive.
    text = re.sub(r"\x1b\[[0-9;]*m", "", log)
    counts = re.findall(
        r"(?m)^([^\t\n]+)\t[^\n]*?\b(\d+) passed(?:, (\d+) skipped)?(?: in | \()", text
    )
    metrics = re.findall(r"endurance (\{.*?\})", text)
    samples = re.findall(
        r"wave (\d+) requests=48 seconds=([\d.]+) rss_bytes (\d+) audit_misses (\d+)", text
    )
    recovery = re.findall(r"database_recovery_ms=(\d+)", text)
    if not metrics or not recovery or len(samples) != 7 or len(counts) < 5:
        raise ValueError("Missing test counts or endurance/recovery records")
    if [int(row[3]) for row in samples] != [48, 96, 144, 192, 240, 288, 288]:
        raise ValueError("Unexpected cold and warm audit counts")
    fields = "requests seconds active_rps sustained_rps p50_ms p95_ms p99_ms api_cpu_s start_rss end_rss peak_rss"
    numbers = json.loads(metrics[-1])
    return {
        "tests": [
            {"job": name, "passed": int(n), "skipped": int(s or 0)} for name, n, s in sorted(counts)
        ],
        "endurance": {k: numbers[k] for k in fields.split()},
        "database_recovery_ms": int(recovery[-1]),
        "waves": [
            dict(wave=int(i), seconds=float(s), rss_bytes=int(r), audit_misses=int(m))
            for i, s, r, m in samples
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=int)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    revision = run("git", "rev-parse", "HEAD").decode().strip()
    pr = json.loads(
        run(
            "gh",
            "pr",
            "view",
            str(args.pr),
            "-R",
            REPO,
            "--json",
            "url,headRefOid,statusCheckRollup",
        )
    )
    checks = checks_for_head(pr, revision)
    ids = set()
    for name in (
        "arm-staging",
        "recovery",
        "frontend",
        "pytest (ubuntu-latest)",
        "pytest (windows-latest)",
        "conda-environment",
    ):
        match = re.fullmatch(
            r"https://github.com/" + REPO + r"/actions/runs/(\d+)/job/(\d+)", checks[name]
        )
        if not match:
            raise ValueError("Unexpected Actions URL")
        ids.add(match[1])
    logs = []
    for key in sorted(ids):
        meta = json.loads(run("gh", "run", "view", key, "-R", REPO, "--json", "headSha,conclusion"))
        if meta != {"headSha": revision, "conclusion": "success"}:
            raise ValueError("CI run does not match the successful candidate")
        logs.append(run("gh", "run", "view", key, "-R", REPO, "--log").decode(errors="replace"))
    evidence = summarize("\n".join(logs))
    evidence.update(
        commit=revision,
        pr=pr["url"],
        successful_checks=checks,
        scope="Isolated CI only. Hosting, satellite execution and independent scientific review are separate gates.",
    )
    files = {name: run("git", "show", f"{revision}:{name}") for name in FILES}
    write_bundle(args.output, files, evidence)
    print(digest(args.output.read_bytes()), args.output)


if __name__ == "__main__":
    main()
