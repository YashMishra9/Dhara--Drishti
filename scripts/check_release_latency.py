"""Concurrent native reference pixel probe against an isolated loopback API."""

import json
import os
import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

from check_processing import ROOT, WEB, serving

API = "http://127.0.0.1:8168/api/v1"


def measure(entry):
    city, (lat, lon) = entry
    body = {"city_id": city, "geometry": {"type": "Point", "coordinates": [lon, lat]}}
    request = Request(
        API + "/area-analysis", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    start = time.perf_counter()
    with urlopen(request, timeout=15) as response:
        result = json.load(response)
    if result["city_id"] != city or result["valid"] != 1 or result["velocity"] is None:
        raise ValueError(f"Missing reference pixel for {city}")
    return (time.perf_counter() - start) * 1000


if __name__ == "__main__":
    cities = json.loads((WEB / "src/data/verified/city_releases.json").read_text("utf-8"))
    pilot = json.loads((WEB / "src/data/verified/delhi_b0_raster_meta.json").read_text("utf-8"))
    points = {pilot["city_id"]: pilot["reference_latlon"]}
    points.update({k: v["meta"]["reference_latlon"] for k, v in cities.items()})
    env = {k: v for k, v in os.environ.items() if not k.startswith("DHARA_")}
    with tempfile.TemporaryDirectory() as folder:
        env.update(DHARA_JOBS_ROOT=folder, DHARA_DRY_RUN_ONLY="1")
        with serving(
            [sys.executable, "scripts/run_api_server.py", "--port", "8168"],
            ROOT,
            env,
            API + "/health",
        ):
            print("First requests (ms)", {k: round(measure((k, v)), 2) for k, v in points.items()})
            with ThreadPoolExecutor(max_workers=4) as pool:
                start = time.perf_counter()
                times = list(pool.map(measure, list(points.items()) * 12))
                print(
                    "Warm requests=%d concurrency=4 p50=%.2fms p95=%.2fms elapsed=%.2fms"
                    % (
                        len(times),
                        statistics.median(times),
                        sorted(times)[int(len(times) * 0.95)],
                        (time.perf_counter() - start) * 1000,
                    )
                )
