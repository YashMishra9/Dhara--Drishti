"""Disposable ARM drill only. Exercise the actual TLS proxy, API and audit store."""

import hashlib
import json
import math
import os
import platform
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

DATA = Path("frontend/src/data/verified")
URL = "https://localhost/api/v1/area-analysis"


def load_batch(index, cities):
    def measure(i):
        meta = cities[i % len(cities)]
        lat, lon = meta["reference_latlon"]
        x = lon + 0.0001 * (index * 16 + i // 3)
        geometry = {"type": "Point", "coordinates": [x, lat]}
        if i % 4 == 0:
            geometry = {
                "type": "Polygon",
                "coordinates": [[[x, lat], [x + 0.002, lat], [x, lat + 0.002], [x, lat]]],
            }
        body = {"city_id": meta["city_id"], "geometry": geometry}
        req = Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        start = time.monotonic()
        with urlopen(req, timeout=15) as response:
            value = json.load(response)
        ms = (time.monotonic() - start) * 1000
        if (
            value["run_id"] != meta["run_id"]
            or value["city_id"] != meta["city_id"]
            or value["geometry"] != geometry
            or value["units"] != meta["units"]
            or (value["velocity"] is None) != (value["valid"] == 0)
        ):
            raise ValueError("Mismatched release or measurement")
        return ms, hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(measure, range(48)))
    return time.monotonic() - started, [r[0] for r in rows], [r[1] for r in rows]


def main():
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("DHARA_PROJECT") != "dhara-drill":
        raise SystemExit("Restricted to the isolated Actions project")
    cities = [json.loads((DATA / "delhi_b0_raster_meta.json").read_bytes())]
    cities.extend(
        c["meta"] for c in json.loads((DATA / "city_releases.json").read_bytes()).values()
    )
    if len(cities) != 3 or platform.machine() != "aarch64":
        raise RuntimeError("Expected the three-city ARM64 drill")
    # Measure PID 1 inside the API container, excluding the client and sampler.
    sampler = """
import json, psutil
from pathlib import Path
p = psutil.Process(1)
hwm = next(s for s in Path('/proc/1/status').read_text().splitlines() if s.startswith('VmHWM:'))
print(json.dumps(dict(peak_rss=int(hwm.split()[1])*1024, rss=p.memory_info().rss,
    born=p.create_time(), cpu=sum(p.cpu_times()[:2]),
    cpu_max=Path('/sys/fs/cgroup/cpu.max').read_text().strip(),
    memory_max=Path('/sys/fs/cgroup/memory.max').read_text().strip())))
"""
    cmd = [
        "docker",
        "compose",
        "--env-file",
        os.environ["DHARA_ENV_FILE"],
        "-p",
        "dhara-drill",
        "-f",
        "ops/compose.yml",
        "exec",
        "-T",
    ]

    def snapshot():
        return json.loads(
            subprocess.check_output(cmd + ["api", "python", "-c", sampler], timeout=10)
        )

    def inserts():
        return int(
            subprocess.check_output(
                cmd
                + [
                    "database",
                    "psql",
                    "-U",
                    "owner",
                    "-d",
                    "dhara",
                    "-Atc",
                    "SELECT count(*) FROM dhara_area_queries",
                ],
                timeout=10,
            )
        )

    before = snapshot()
    peak_rss = max(before["rss"], before["peak_rss"])
    quota, period = map(int, before["cpu_max"].split())
    if quota / period > 1.5 or int(before["memory_max"]) > 2 * 1024**3:
        raise RuntimeError("Viewer budget not enforced")
    print("budget", before, flush=True)
    samples = []
    active = 0
    previous = []
    baseline = inserts()
    start = time.monotonic()
    for wave in range(7):
        # Two bursts per rolling minute leave space for health checks.
        if wave:
            time.sleep(32)
        elapsed, timings, digests = load_batch(min(wave, 5), cities)
        previous_count = inserts() - baseline
        if previous_count != 48 * min(wave + 1, 6) or (wave == 6 and previous != digests):
            raise ValueError("Unexpected audit count or warm response changed")
        previous = digests
        samples.extend(timings)
        active += elapsed
        after = snapshot()
        peak_rss = max(peak_rss, after["rss"], after["peak_rss"])
        if after["born"] != before["born"]:
            raise RuntimeError("Unexpected API restart")
        print(
            "wave",
            wave + 1,
            "requests=48 seconds=%.3f" % elapsed,
            "rss_bytes",
            after["rss"],
            "audit_misses",
            previous_count,
            flush=True,
        )
    duration = time.monotonic() - start
    info = dict(
        api_cpu_s=round(after["cpu"] - before["cpu"], 3),
        start_rss=before["rss"],
        end_rss=after["rss"],
        peak_rss=peak_rss,
    )
    samples.sort()
    info.update(
        requests=len(samples),
        seconds=round(duration, 2),
        active_rps=round(len(samples) / active, 2),
        sustained_rps=round(len(samples) / duration, 2),
        **{
            f"p{q}_ms": round(samples[math.ceil(len(samples) * q / 100) - 1], 2)
            for q in (50, 95, 99)
        },
    )
    print("endurance", json.dumps(info, sort_keys=True))


if __name__ == "__main__":
    main()
