"""Run after a loopback Next build. Only generates temporary synthetic inputs."""

import argparse
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
from prepare_cpu_fixture import prepare

from dhara_drishti.acquisition.manifest import sha256_file

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend"
API = "http://127.0.0.1:8181/api/v1"


@contextmanager
def serving(cmd, cwd, env, url):
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.DEVNULL)
    try:
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError("Local service failed to start")
            try:
                with urlopen(url, timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("Local service did not become ready")
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def prepare_cases(folder):
    success = prepare(folder / "bowl")
    failure = prepare(folder / "flat")
    cube = failure.parent / "cube.npy"
    np.save(cube, np.zeros_like(np.load(cube)))
    raw = json.loads(failure.read_bytes())
    raw["artifacts"][0]["sha256"] = sha256_file(cube)
    failure.write_text(json.dumps(raw), encoding="utf8")
    return success, failure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixtures-only",
        action="store_true",
        help="Create a fresh synthetic input pair for an isolated remote worker.",
    )
    args = parser.parse_args()
    base = ROOT / "tmp/processing-inputs"
    base.mkdir(parents=True, exist_ok=True)
    if args.fixtures_only:
        folder = Path(tempfile.mkdtemp(prefix="acceptance-", dir=base))
        for path in prepare_cases(folder):
            print(path.relative_to(ROOT).as_posix())
        return
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        folder = Path(tmp)
        success, failure = prepare_cases(folder)
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            in {
                "PATH",
                "SYSTEMROOT",
                "SYSTEMDRIVE",
                "PROGRAMDATA",
                "APPDATA",
                "PROGRAMFILES",
                "PROGRAMFILES(X86)",
                "WINDIR",
                "TEMP",
                "TMP",
                "HOME",
                "USERPROFILE",
                "LOCALAPPDATA",
                "LANG",
                "PLAYWRIGHT_BROWSERS_PATH",
            }
        }
        token = secrets.token_hex()
        server_env = dict(
            env,
            DHARA_RUNNER_TOKEN=token,
            DHARA_JOBS_ROOT=str(folder / "jobs"),
            DHARA_CORS_ORIGINS="http://127.0.0.1:3161",
        )

        def api():
            return serving(
                [sys.executable, "scripts/run_api_server.py", "--port", "8181"],
                ROOT,
                server_env,
                API + "/health",
            )

        def history():
            with urlopen(
                Request(API + "/jobs", headers={"Authorization": "Bearer " + token}), timeout=5
            ) as stream:
                return json.load(stream)

        with (
            api(),
            serving(
                [
                    "node",
                    "node_modules/next/dist/bin/next",
                    "start",
                    "-H",
                    "127.0.0.1",
                    "-p",
                    "3161",
                ],
                WEB,
                env,
                "http://127.0.0.1:3161/processing",
            ),
        ):
            subprocess.run(
                ["node", "scripts/check-processing.mjs"],
                cwd=WEB,
                env=dict(
                    env,
                    VIEWER="http://127.0.0.1:3161",
                    ORIGIN="http://127.0.0.1:8181",
                    DHARA_RUNNER_TOKEN=token,
                    DHARA_TEST_MANIFEST=success.relative_to(ROOT).as_posix(),
                    DHARA_TEST_FAILURE=failure.relative_to(ROOT).as_posix(),
                ),
                check=True,
                timeout=180,
            )
            before = history()
        with api():
            after = history()
            if before != after or after["count"] != 8:
                raise RuntimeError("Restart mismatch")
            print("Isolated API restart preserved all eight receipts.")


if __name__ == "__main__":
    main()
