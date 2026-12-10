"""Opt-in ASF burst acquisition and staging for the ISCE2 candidate."""

import json
import netrc
import os
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from dhara_drishti.config import CityConfig
from dhara_drishti.telemetry.manifest import write_json
from dhara_drishti.telemetry.profiler import CostLedger, profile_stage

from .asf_transport import assemble_safe, split_staging_available
from .aux_data import RemoteAuxiliary, parse_auxiliary, stage_auxiliary
from .manifest import Artifact, verify_artifacts
from .sentinel1 import query_sar_inventory

BURST_ID = re.compile(r"S1[A-Z]?_(\d+)_IW([123])_(\d{8})T\d{6}_(VV|HH)_[A-Z0-9]+-BURST")


@dataclass(frozen=True)
class BurstPlan:
    groups: tuple[tuple[str, ...], ...]
    dates: tuple[date, ...]
    swath: int
    polarization: str
    dem: Artifact
    dem_sidecars: tuple[Artifact, ...]
    orbits: tuple[Artifact, ...]
    aux: tuple[Artifact, ...]
    min_free_bytes: int
    dem_source: str | None = None


def _select_dem(raw: dict, city: CityConfig) -> tuple[dict, list, str | None]:
    if "dem_candidates" not in raw:
        return raw["dem"], raw["dem_sidecars"], None
    if "dem" in raw or "dem_sidecars" in raw:
        raise ValueError("Use either explicit DEM inputs or dem_candidates")
    candidates = raw["dem_candidates"]
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("dem_candidates must be a non-empty ordered list")
    west, south, east, north = city.aoi_bounds
    selected = None
    names = set()
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("Each DEM candidate must be a mapping")
        source = candidate.get("source")
        bounds = candidate.get("bounds_wsen")
        if not isinstance(source, str) or not source.strip() or source in names:
            raise ValueError("DEM candidates must have unique source names")
        names.add(source)
        if (
            not isinstance(bounds, list)
            or len(bounds) != 4
            or any(type(value) not in (int, float) or not isfinite(value) for value in bounds)
            or not (-180 <= bounds[0] < bounds[2] <= 180 and -90 <= bounds[1] < bounds[3] <= 90)
        ):
            raise ValueError(f"Invalid WGS84 coverage bounds for DEM source {source}")
        if (
            selected is None
            and bounds[0] <= west < east <= bounds[2]
            and bounds[1] <= south < north <= bounds[3]
        ):
            selected = candidate
    if selected is None:
        raise ValueError("No DEM candidate covers the configured AOI")
    return selected["dem"], selected["dem_sidecars"], selected["source"]


def load_burst_plan(raw: dict, path: Path, city: CityConfig) -> BurstPlan:
    groups = tuple(tuple(group) for group in raw["burst_groups"])
    if len(groups) < 3 or any(not group for group in groups):
        raise ValueError("Need at least three non-empty burst groups")
    dates = []
    footprint = None
    for group in groups:
        matches = [BURST_ID.fullmatch(granule) for granule in group]
        if any(match is None for match in matches):
            raise ValueError("Invalid ASF co-polarized burst granule ID")
        ids, swaths, days, polarizations = zip(*(match.groups() for match in matches))
        numbers = sorted(map(int, ids))
        if (
            len(set(swaths)) != 1
            or len(set(days)) != 1
            or len(set(polarizations)) != 1
            or numbers != list(range(numbers[0], numbers[0] + len(numbers)))
        ):
            raise ValueError(
                "Each group must contain contiguous bursts in one swath, date and polarization"
            )
        key = (tuple(numbers), int(swaths[0]), polarizations[0])
        if footprint is not None and footprint != key:
            raise ValueError("Every epoch must cover the same burst footprint and polarization")
        footprint = key
        day = datetime.strptime(days[0], "%Y%m%d").date()
        if not city.start_date <= day <= city.end_date or (dates and day <= dates[-1]):
            raise ValueError(
                "Burst groups must be ordered by unique dates in the configured window"
            )
        dates.append(day)

    dem_spec, sidecar_specs, dem_source = _select_dem(raw, city)
    dem = parse_auxiliary(dem_spec, path.parent)
    sidecars = tuple(parse_auxiliary(item, path.parent) for item in sidecar_specs)
    orbits = tuple(parse_auxiliary(item, path.parent) for item in raw["orbits"])
    aux = tuple(parse_auxiliary(item, path.parent) for item in raw["aux"])
    dem_group = (dem, *sidecars)
    if len(sidecars) != 2 or {item.path.name for item in sidecars} != {
        dem.path.name + suffix for suffix in (".xml", ".vrt")
    }:
        raise ValueError("Supply ISCE WGS84 DEM .xml and .vrt sidecars alongside the DEM")
    if any(
        isinstance(item, RemoteAuxiliary) != isinstance(dem, RemoteAuxiliary) for item in dem_group
    ):
        raise ValueError("DEM and sidecars must all be local or all be remote")
    if not isinstance(dem, RemoteAuxiliary) and any(
        item.path.parent != dem.path.parent for item in sidecars
    ):
        raise ValueError("Local DEM and sidecars must share a directory")
    if not orbits or any(item.path.suffix.upper() != ".EOF" for item in orbits) or not aux:
        raise ValueError("Supply Sentinel-1 EOF orbits and auxiliary calibration files")
    for files in (orbits, aux):
        if len({item.path.name.casefold() for item in files}) != len(files):
            raise ValueError("Auxiliary inputs must have unique filenames within their group")
    free = raw["min_free_bytes"]
    if type(free) is not int or free <= 0:
        raise ValueError("Set a positive min_free_bytes based on the pilot stack size")
    return BurstPlan(
        groups,
        tuple(dates),
        footprint[1],
        footprint[2],
        dem,
        sidecars,
        orbits,
        aux,
        free,
        dem_source,
    )


def earthdata_configured() -> bool:
    if os.getenv("EARTHDATA_TOKEN") or (
        os.getenv("EARTHDATA_USERNAME") and os.getenv("EARTHDATA_PASSWORD")
    ):
        return True
    try:
        credentials = netrc.netrc().authenticators("urs.earthdata.nasa.gov")
        return bool(credentials and credentials[0] and credentials[2])
    except (OSError, netrc.NetrcParseError):
        return False


def _http_statuses(stderr: str) -> set[int]:
    matches = re.findall(
        r"\b(?:HTTP(?: Error)?[ /:]+|ClientResponseError:\s*|status[=: ]+)([45]\d{2})\b"
        r"|(\b[45]\d{2})\s+(?:Unauthorized|Forbidden|Client Error|Server Error|Service Unavailable|Bad Gateway|Gateway Timeout)",
        stderr,
        re.IGNORECASE,
    )
    return {int(first or second) for first, second in matches}


def _validate_safe_product(safe: Path) -> None:
    manifest = safe / "manifest.safe"
    measurements = [*(safe / "measurement").glob("*.tif"), *(safe / "measurement").glob("*.tiff")]
    annotations = list((safe / "annotation").glob("*.xml"))
    if not manifest.is_file() or not measurements or not annotations:
        raise ValueError(
            "Burst SAFE is missing manifest.safe, TIFF measurements, or annotation XML"
        )
    for xml_path in (manifest, *annotations):
        try:
            ElementTree.parse(xml_path)
        except ElementTree.ParseError as exc:
            raise ValueError(f"Malformed XML in SAFE member {xml_path.name}") from exc
    for measurement in measurements:
        with measurement.open("rb") as stream:
            signature = stream.read(4)
        if signature not in (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"):
            raise ValueError(f"Invalid TIFF signature in SAFE member {measurement.name}")


def repackage(
    executable: str, granules: tuple[str, ...], target: Path, *, timeout: float | None = None
) -> Path:
    for attempt in range(3):
        with TemporaryDirectory(dir=target) as attempt_dir:
            with subprocess.Popen(
                [executable, *granules, "--output-dir", attempt_dir],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
            ) as process:
                try:
                    _, stderr = process.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                    raise RuntimeError("burst2safe timed out before producing a SAFE") from None
            if process.returncode == 0:
                safes = list(Path(attempt_dir).glob("*.SAFE"))
                if len(safes) != 1 or not safes[0].is_dir() or safes[0].is_symlink():
                    raise ValueError("Expected one SAFE directory per acquisition")
                _validate_safe_product(safes[0])
                final = target / safes[0].name
                safes[0].rename(final)
                return final

            # OAuth URLs and upstream diagnostics may contain session details.
            statuses = _http_statuses(stderr)
            if denied := statuses & {401, 403}:
                codes = ", ".join(str(code) for code in sorted(denied))
                raise RuntimeError(
                    f"ASF burst access denied (HTTP {codes}); check Earthdata credentials, "
                    "ASF Data Access authorization, and the ASF EULA"
                )
            if any(code < 500 for code in statuses):
                raise RuntimeError(
                    f"burst2safe exited {process.returncode}; check burst IDs and tool setup"
                )
            if attempt == 2:
                if statuses:
                    raise RuntimeError("burst2safe HTTP 5xx persisted after three attempts")
                raise RuntimeError(
                    f"burst2safe exited {process.returncode} after three attempts; check burst IDs and network connectivity"
                )
        time.sleep(2**attempt)
    raise AssertionError("burst2safe retry loop did not complete")


def _safe_files(directory: Path) -> dict[str, Path]:
    safes = list(directory.glob("*.SAFE"))
    if len(safes) != 1 or not safes[0].is_dir() or safes[0].is_symlink():
        raise ValueError(f"Expected a single SAFE directory in {directory}")
    paths = sorted(safes[0].rglob("*"))
    if any(path.is_symlink() for path in paths):
        raise ValueError(f"Unexpected symlink in {safes[0]}")
    return {path.relative_to(directory).as_posix(): path for path in paths if path.is_file()}


def _stage_epoch(
    executable: str | None, group: tuple[str, ...], target: Path, ledger: CostLedger
) -> list[dict]:
    if target.exists():
        with profile_stage("verify_staged_epoch", target, ledger, module_id="MOD-03"):
            record = json.loads((target / "checkpoint.json").read_text(encoding="utf-8"))
            files = _safe_files(target)
            expected = {item["path"]: item["sha256"] for item in record["files"]}
            if tuple(record["granules"]) != group or set(files) != set(expected):
                raise ValueError(
                    f"Staged epoch inventory does not match the requested burst group: {target}"
                )
            verify_artifacts(tuple(Artifact(path, expected[name]) for name, path in files.items()))
        return record["files"]

    if executable is None:
        raise RuntimeError("burst2safe is required to stage a missing epoch")
    with TemporaryDirectory(dir=target.parent) as attempt_dir:
        epoch = Path(attempt_dir) / "epoch"
        epoch.mkdir()
        if split_staging_available():
            assemble_safe(group, epoch, ledger, _validate_safe_product)
        else:
            ledger.raw_download_gb = None  # Standalone CLI cannot expose transport bytes.
            with profile_stage(
                "authenticated_burst_staging",
                epoch,
                ledger,
                module_id="MOD-03",
                kind="combined_staging",
                scratch_dir=Path(attempt_dir),
            ):
                repackage(executable, group, epoch)
        with profile_stage(
            "fingerprint_staged_bursts",
            epoch,
            ledger,
            module_id="MOD-03",
            scratch_dir=Path(attempt_dir),
        ):
            rows = []
            for name, path in _safe_files(epoch).items():
                if not path.stat().st_size:
                    raise ValueError(f"Empty staged artifact: {path}")
                with path.open("rb") as file:
                    digest = sha256()
                    for block in iter(lambda: file.read(1024 * 1024), b""):
                        digest.update(block)
                rows.append({"path": name, "sha256": digest.hexdigest()})
            write_json(epoch / "checkpoint.json", {"granules": group, "files": rows})
            epoch.rename(target)
    return rows


@dataclass(frozen=True)
class StagedBurstInputs:
    safe_root: Path
    plan: BurstPlan
    manifest_path: Path


def stage_bursts(
    plan: BurstPlan, city: CityConfig, root: Path, ledger: CostLedger
) -> StagedBurstInputs:
    executable = shutil.which("burst2safe")
    missing_epoch = any(not (root / day.isoformat()).exists() for day in plan.dates)
    if missing_epoch and (not earthdata_configured() or executable is None):
        raise RuntimeError(
            "Set Earthdata username/password, ~/.netrc or EARTHDATA_TOKEN "
            "and install burst2safe on PATH"
        )
    if shutil.disk_usage(root.parent).free < plan.min_free_bytes:
        raise OSError("Free space below min_free_bytes")
    with profile_stage("asf_catalog", root.parent, ledger, module_id="MOD-03"):
        inventory = query_sar_inventory(city)
        ids = {feature["properties"]["sceneName"] for feature in inventory.catalog["features"]}
        missing = set().union(*map(set, plan.groups)) - ids
        if missing:
            raise ValueError(
                f"Selected bursts absent from city/track ASF inventory: {sorted(missing)}"
            )
        sources = (plan.dem, *plan.dem_sidecars, *plan.orbits, *plan.aux)
        verify_artifacts(tuple(item for item in sources if not isinstance(item, RemoteAuxiliary)))
    root.mkdir(exist_ok=True)
    auxiliary_dir = root.parent / "auxiliary_inputs"
    plan = replace(
        plan,
        dem=stage_auxiliary(plan.dem, auxiliary_dir / "dem", ledger),
        dem_sidecars=tuple(
            stage_auxiliary(item, auxiliary_dir / "dem", ledger) for item in plan.dem_sidecars
        ),
        orbits=tuple(
            stage_auxiliary(item, auxiliary_dir / "orbits", ledger) for item in plan.orbits
        ),
        aux=tuple(
            stage_auxiliary(item, auxiliary_dir / "calibration", ledger) for item in plan.aux
        ),
    )
    auxiliary_transfer_bytes = ledger.transfer_bytes
    files = []
    reused_epochs = []
    for day, group in zip(plan.dates, plan.groups):
        target = root / day.isoformat()
        if target.exists():
            reused_epochs.append(day.isoformat())
        for item in _stage_epoch(executable, group, target, ledger):
            files.append({**item, "path": f"{target.name}/{item['path']}"})
    manifest_path = root / "acquisition_manifest.json"
    with profile_stage("write_acquisition_manifest", root, ledger, module_id="MOD-03"):
        write_json(
            manifest_path,
            {
                "city_id": city.city_id,
                "relative_orbit": city.relative_orbit,
                "direction": city.direction,
                "date_window": [city.start_date.isoformat(), city.end_date.isoformat()],
                "files": files,
                "auxiliary_sources": json.loads(
                    json.dumps([asdict(item) for item in sources], default=str)
                ),
                "resolved_auxiliary": json.loads(
                    json.dumps(
                        [
                            asdict(item)
                            for item in (plan.dem, *plan.dem_sidecars, *plan.orbits, *plan.aux)
                        ],
                        default=str,
                    )
                ),
                "burst_groups": plan.groups,
                "dem_source": plan.dem_source,
                "nominal_days": inventory.nominal_days,
                "catalog_scene_ids": sorted(ids),
                "observed_dates_by_burst": json.loads(
                    json.dumps(getattr(inventory, "observed_dates_by_burst", None), default=str)
                ),
                "auxiliary_transfer_bytes": auxiliary_transfer_bytes,
                "burst_transfer_bytes": None
                if ledger.download_bytes is None
                else ledger.download_bytes - (auxiliary_transfer_bytes or 0),
                "reused_epochs": reused_epochs,
                "gaps": json.loads(
                    json.dumps([asdict(gap) for gap in inventory.gaps], default=str)
                ),
                "staged_bytes": sum((root / item["path"]).stat().st_size for item in files),
                "download_bytes": ledger.download_bytes,
            },
        )
    return StagedBurstInputs(root, plan, manifest_path)
