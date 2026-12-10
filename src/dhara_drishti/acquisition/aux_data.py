"""Resolve local or checksum-pinned public auxiliary files."""

import re
import time
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from dhara_drishti.telemetry.profiler import CostLedger, profile_stage

from .manifest import Artifact, verify_artifacts


@dataclass(frozen=True)
class RemoteAuxiliary(Artifact):
    url: str


def public_https_url(url: str) -> bool:
    parts = urlsplit(url)
    return (
        parts.scheme == "https"
        and bool(parts.hostname)
        and parts.username is None
        and parts.password is None
        and not parts.query
        and not parts.fragment
    )


def parse_auxiliary(item: dict, base: Path) -> Artifact:
    digest = item["sha256"]
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Auxiliary SHA-256 must be a lowercase hex digest")
    if "url" in item:
        url, filename = item["url"], item.get("filename")
        if "path" in item or not isinstance(url, str) or not public_https_url(url):
            raise ValueError(
                "Specify a public HTTPS auxiliary URL without credentials or query parameters"
            )
        if not isinstance(filename, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]*", filename
        ):
            raise ValueError("A remote auxiliary file needs a safe local filename")
        return RemoteAuxiliary(Path(filename), digest, url)
    target = (base / item["path"]).resolve()
    if not target.is_file() or not target.stat().st_size:
        raise ValueError(f"Missing or empty local auxiliary file: {target}")
    return Artifact(target, digest)


def fetch_auxiliary(source: RemoteAuxiliary, target: Path, ledger: CostLedger) -> Path:
    """Stream to a private file and publish only after verifying the expected checksum."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        verify_artifacts((Artifact(target, source.sha256),))
        return target
    for attempt in range(3):
        temporary = None
        try:
            with (
                urlopen(source.url, timeout=60) as response,
                NamedTemporaryFile(dir=target.parent, delete=False) as stream,
            ):
                temporary = Path(stream.name)
                if not public_https_url(response.geturl()):
                    raise ValueError("Auxiliary download redirected outside public HTTPS")
                digest = sha256()
                size = 0
                for block in iter(lambda: response.read(1024 * 1024), b""):
                    ledger.record_transfer(len(block))
                    size += len(block)
                    stream.write(block)
                    digest.update(block)
            if not size or digest.hexdigest() != source.sha256:
                raise ValueError(f"Auxiliary SHA-256 mismatch or empty output: {target.name}")
            temporary.replace(target)
            return target
        except HTTPError as exc:
            exc.close()
            if attempt == 2 or not 500 <= exc.code <= 599:
                raise RuntimeError(
                    f"Auxiliary download failed with HTTP {exc.code}: {target.name}"
                ) from exc
            time.sleep(2**attempt)
        except (URLError, TimeoutError, OSError) as exc:
            if attempt == 2:
                raise RuntimeError(
                    f"Auxiliary download failed after 3 attempts ({type(exc).__name__}): {target.name}"
                ) from exc
            time.sleep(2**attempt)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    raise AssertionError("Auxiliary download retry loop did not complete")


def stage_auxiliary(source: Artifact, directory: Path, ledger: CostLedger) -> Artifact:
    if not isinstance(source, RemoteAuxiliary):
        return source
    target = directory / source.path.name
    if target.exists():
        cached = Artifact(target, source.sha256)
        with profile_stage(
            f"verify_staged_auxiliary:{source.path.name}", directory, ledger, module_id="MOD-03"
        ):
            verify_artifacts((cached,))
        return cached
    with profile_stage(
        f"download_auxiliary:{source.path.name}",
        directory,
        ledger,
        module_id="MOD-03",
        kind="download",
    ):
        path = fetch_auxiliary(source, target, ledger)
    return Artifact(path, source.sha256)


def discover_precise_asf_orbit(scene_id: str) -> dict[str, str]:
    """Resolve a full Sentinel-1 SLC scene to its public, covering POEORB object."""
    scene = re.fullmatch(
        r"(S1[A-D])_IW_SLC__[A-Z0-9]{4}_(\d{8}T\d{6})_(\d{8}T\d{6})_\d{6}_[A-F0-9]{6}_[A-F0-9]{4}",
        scene_id,
    )
    if scene is None:
        raise ValueError("Expected a full Sentinel-1 IW SLC scene ID")
    endpoint = f"https://s1-orbits.asf.alaska.edu/scene/{scene_id}"
    with urlopen(Request(endpoint, method="HEAD"), timeout=20) as response:
        url = response.geturl()
    parts = urlsplit(url)
    orbit = re.fullmatch(
        r"/AUX_POEORB/((S1[A-D])_OPER_AUX_POEORB_[A-Z0-9]+_\d{8}T\d{6}_V(\d{8}T\d{6})_(\d{8}T\d{6})\.EOF)",
        parts.path,
    )
    if (
        not public_https_url(url)
        or parts.hostname
        not in (
            "s1-orbits.s3.amazonaws.com",
            "s1-orbits.s3.us-west-2.amazonaws.com",
        )
        or orbit is None
    ):
        raise ValueError("ASF did not return a public precise POEORB file")
    filename, spacecraft, orbit_start, orbit_stop = orbit.groups()
    mission, scene_start, scene_stop = scene.groups()
    timestamps = [
        datetime.strptime(value, "%Y%m%dT%H%M%S")
        for value in (orbit_start, scene_start, scene_stop, orbit_stop)
    ]
    if mission != spacecraft or timestamps != sorted(timestamps):
        raise ValueError("ASF orbit does not cover the spacecraft and full sensing interval")
    return {"filename": filename, "url": url}
