"""Guarded dry run or approved offline crop. Verify the receipt again after restart."""

import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Job endpoint redirected. Check the configured API origin.")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def crop_request():
    from check_prod06_crop import ROOT, check_files, verified_epochs, verify_stack

    base = ROOT / "tmp/processing-inputs/kolkata"
    manifest = base / "staged.json"
    epochs = verified_epochs()
    check_files(base / "chips", epochs)
    raw = manifest.read_bytes()
    verify_stack(base, json.loads(raw), epochs)
    return {
        "city_id": "kolkata",
        "experiment_id": "baseline_b0",
        "input_manifest": manifest.relative_to(ROOT).as_posix(),
    }, hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["dry-run", "kolkata", "verify"])
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    origin = os.environ["ORIGIN"]
    require(
        re.fullmatch(
            r"https://[a-zA-Z0-9.-]+(:[0-9]+)?|http://(127\.0\.0\.1|localhost):[0-9]+", origin
        ),
        "Use an HTTPS origin or HTTP loopback",
    )
    token = os.environ["DHARA_RUNNER_TOKEN"].strip()
    require(token, "Missing runner token")
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def call(path="", data=None):
        req = Request(
            origin + "/api/v1/jobs" + path,
            None if data is None else json.dumps(data).encode(),
            {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        )
        with opener.open(req, timeout=15) as stream:
            if path.endswith("/arrays_npz"):
                return hashlib.file_digest(stream, "sha256").hexdigest()
            return json.load(stream)

    if args.action == "verify":
        saved = json.loads(args.receipt.read_bytes())
        require(saved["origin"] == origin, "Receipt belongs to a different API")
        key = saved["job_id"]
    else:
        require(not args.receipt.exists(), "Use verify on an existing receipt")
        request = {}
        real = args.action == "kolkata"
        if real:
            request, digest = crop_request()
            pre = call("/preflight", request)
            require(
                pre["ready"]
                and pre["input_mode"] == "staged_coreg"
                and pre["input_sha256"] == digest,
                "Preflight rejected the registered offline crop. Inspect the Processing Centre.",
            )
            request.update(expected_config_hash=pre["config_hash"], expected_input_sha256=digest)
        dry = call(data={**request, "dry_run": True})
        require(dry["dry_run"] and dry["status"] == "COMPLETED", "Dry run failed")
        job = dry
        if real:
            job = call(data={**request, "idempotency_key": "crop-" + digest})
        key = job["job_id"]
        # Preserve the ID first, even if polling is interrupted.
        saved = dict(
            origin=origin,
            job_id=key,
            config_hash=job["config_hash"],
            input_sha256=job["input_sha256"],
            dry_run=not real,
        )
        with args.receipt.open("x", encoding="utf8") as out:
            json.dump(saved, out)

    require(re.fullmatch("job_[0-9a-f]{32}", key), "Invalid job ID")
    deadline = time.monotonic() + 220
    while True:
        job = call("/" + key)
        if job["status"] not in {"QUEUED", "RUNNING", "CANCEL_REQUESTED"}:
            break
        require(time.monotonic() < deadline, "Worker timeout. Inspect the recorded job ID.")
        time.sleep(2)
    require(job["status"] == "COMPLETED", f"{key} did not complete")
    for field in ("job_id", "config_hash", "input_sha256", "dry_run"):
        require(saved[field] == job[field], "Job identity changed")
    if not job["dry_run"]:
        result = job["result"]
        require(
            job["city_id"] == "kolkata"
            and job["input_mode"] == "staged_coreg"
            and result["geometry"] == "LOS"
            and result["units"] == "mm/yr"
            and result["valid_pixels"] > 0
            and job["telemetry"]["stages_completed"],
            "Missing verified LOS result or telemetry",
        )
        require(
            call("/" + key + "/artifacts/arrays_npz")
            == result["artifacts"]["arrays_npz"]["sha256"],
            "Artifact checksum mismatch",
        )
    fingerprint = hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()
    if "sha256" in saved:
        require(saved["sha256"] == fingerprint, "Receipt changed after restart")
        require(
            saved.get("telemetry") == job["telemetry"] and saved.get("result") == job.get("result"),
            "Local receipt differs from worker evidence",
        )
    else:
        saved.update(sha256=fingerprint, telemetry=job["telemetry"], result=job.get("result"))
        temp = args.receipt.with_suffix(".pending")
        with temp.open("x", encoding="utf8") as out:
            json.dump(saved, out, indent=2)
        temp.replace(args.receipt)
    print(key)


if __name__ == "__main__":
    main()
