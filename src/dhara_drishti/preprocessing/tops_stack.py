"""Execute the opt-in ISCE2 topsStack SLC workflow and validate its radar products."""

import os
import re
import shutil
import subprocess
import sys
import sysconfig
from dataclasses import asdict
from math import isfinite
from pathlib import Path

from dhara_drishti.acquisition.burst_staging import BurstPlan, _validate_safe_product
from dhara_drishti.acquisition.manifest import Epoch
from dhara_drishti.config import CityConfig
from dhara_drishti.telemetry.manifest import write_json

from .residual_qc import measure_stack_offsets


def _nonempty(path: Path) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"Missing or empty topsStack product: {path}")


def _finite_values(values: list[float], path: Path) -> list[float]:
    if not values or not all(map(isfinite, values)):
        raise ValueError(f"Missing or non-finite values in {path}")
    return values


def safe_shell_path(path: Path) -> bool:
    return bool(re.fullmatch(r"[/A-Za-z0-9_.-]+", str(path)))


def _isce_tool_dirs() -> tuple[Path, ...]:
    prefix = Path(sys.prefix)
    purelib = Path(sysconfig.get_path("purelib"))
    return (
        prefix / "share" / "isce2" / "topsStack",
        purelib / "isce" / "applications",
        prefix / "bin",
    )


def expose_isce_environment() -> None:
    """Expose installed ISCE2 topsStack scripts and applications on PATH/env when present."""
    extra_path = [str(folder) for folder in _isce_tool_dirs() if folder.is_dir()]
    if extra_path:
        current_path = os.environ.get("PATH", "")
        parts = [p for p in current_path.split(os.pathsep) if p]
        missing_dirs = [d for d in extra_path if d not in parts]
        if missing_dirs:
            os.environ["PATH"] = os.pathsep.join([*missing_dirs, *parts])
    isce_share = Path(sys.prefix) / "share" / "isce2"
    if isce_share.is_dir():
        current_pp = os.environ.get("PYTHONPATH", "")
        parts_pp = [p for p in current_pp.split(os.pathsep) if p]
        if str(isce_share) not in parts_pp:
            os.environ["PYTHONPATH"] = os.pathsep.join([str(isce_share), *parts_pp])
    proj_dir = Path(sys.prefix) / "share" / "proj"
    gdal_dir = Path(sys.prefix) / "share" / "gdal"
    gdal_plugins = Path(sys.prefix) / "lib" / "gdalplugins"
    if proj_dir.is_dir():
        os.environ.setdefault("PROJ_DATA", str(proj_dir))
        os.environ.setdefault("PROJ_LIB", str(proj_dir))
    if gdal_dir.is_dir():
        os.environ.setdefault("GDAL_DATA", str(gdal_dir))
    if gdal_plugins.is_dir():
        os.environ.setdefault("GDAL_DRIVER_PATH", str(gdal_plugins))


def run_tops_stack(
    plan: BurstPlan, city: CityConfig, staged: Path, work: Path
) -> tuple[Epoch, ...]:
    expose_isce_environment()
    executable = shutil.which("stackSentinel.py")
    bash = shutil.which("bash")
    if not executable or not bash:
        raise RuntimeError("Run on Linux/WSL2 with ISCE2 topsStack and bash on PATH")
    nesd = len(plan.groups[0]) > 1
    if nesd and not shutil.which("looks.py"):
        raise RuntimeError("ISCE2 NESD requires looks.py from isce/applications on PATH")
    safes = sorted(staged.glob("*/*.SAFE"))
    if len(safes) != len(plan.dates):
        raise ValueError("Expected one staged SAFE per planned epoch")
    # topsStack emits shell scripts containing unquoted paths.
    if any(not safe_shell_path(path) for path in (work, *safes, plan.dem.path)):
        raise ValueError(
            "topsStack requires Linux paths without whitespace or shell metacharacters"
        )
    if shutil.disk_usage(work.parent).free < plan.min_free_bytes:
        raise OSError("Free space below min_free_bytes before co-registration")
    for safe in safes:
        _validate_safe_product(safe)
    work.mkdir()
    for name, artifacts in (("orbits", plan.orbits), ("aux", plan.aux)):
        folder = work / name
        folder.mkdir()
        for artifact in artifacts:
            shutil.copy2(artifact.path, folder / artifact.path.name)
    safe_list = work / "safe_list.txt"
    safe_list.write_text("".join(f"{path}\n" for path in safes), encoding="utf-8")
    west, south, east, north = city.aoi_bounds
    dates = [day.strftime("%Y%m%d") for day in plan.dates]
    command = [
        executable,
        "-s",
        str(safe_list),
        "-w",
        str(work),
        "-d",
        str(plan.dem.path),
        "-o",
        str(work / "orbits"),
        "-a",
        str(work / "aux"),
        "-W",
        "slc",
        "-b",
        f"{south} {north} {west} {east}",
        "-n",
        str(plan.swath),
        "-p",
        plan.polarization.lower(),
        "-m",
        dates[0],
        "-C",
        "NESD" if nesd else "geometry",
        "--num_proc",
        "1",
    ]
    log = work / "topsstack.log"

    def run_step(args, description, output):
        if subprocess.run(args, cwd=work, stdout=output, stderr=subprocess.STDOUT).returncode:
            output.flush()
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 4096))
                tail = stream.read().decode(errors="replace").strip()
            raise RuntimeError(f"topsStack {description} failed; see {log}\n{tail}")

    with log.open("wb") as output:
        run_step(command, "script generation", output)
        scripts = sorted(path for path in (work / "run_files").glob("run_*") if path.is_file())
        if not scripts:
            raise ValueError("topsStack did not generate run scripts")
        for script in scripts:
            run_step([bash, "-e", str(script)], script.name, output)

    return validate_tops_stack_products(plan, city, work)


def validate_tops_stack_products(
    plan: BurstPlan, city: CityConfig, work: Path
) -> tuple[Epoch, ...]:
    """Validate outputs from a completed CPU or manually resumed topsStack run."""
    dates = [day.strftime("%Y%m%d") for day in plan.dates]
    nesd = len(plan.groups[0]) > 1
    merged = work / "merged"
    geometry = merged / "geom_reference"
    for name in ("lat", "lon", "hgt", "los"):
        _nonempty(geometry / f"{name}.rdr.full")
        _nonempty(geometry / f"{name}.rdr.full.xml")
    epochs = []
    offsets = {}
    for day, stamp in zip(plan.dates, dates):
        slc = merged / "SLC" / stamp / f"{stamp}.slc.full"
        _nonempty(slc)
        _nonempty(Path(str(slc) + ".xml"))
        baseline = 0.0  # The stack reference defines the relative baseline origin.
        if stamp != dates[0]:
            pair = f"{dates[0]}_{stamp}"
            path = work / "baselines" / pair / f"{pair}.txt"
            values = re.findall(r"^Bperp \(average\):\s*(\S+)", path.read_text(), flags=re.M)
            (baseline,) = _finite_values(list(map(float, values)), path)
            if nesd:
                offsets[stamp] = {}
                for axis in ("azimuth", "range"):
                    path = work / "misreg" / axis / "dates" / f"{stamp}.txt"
                    offsets[stamp][axis] = _finite_values(
                        list(map(float, path.read_text().split())), path
                    )
        epochs.append(Epoch(stamp, day, baseline))
    write_json(
        work / "coreg_stack_manifest.json",
        {
            "geometry": "radar",
            "reference_date": dates[0],
            "coregistration": "NESD" if nesd else "geometry",
            "slc_dir": "merged/SLC",
            "geometry_dir": "merged/geom_reference",
            "baseline_dir": "merged/baselines",
            "estimated_misregistration_px": offsets,
            "epochs": [
                {**asdict(epoch), "acquisition_date": epoch.acquisition_date.isoformat()}
                for epoch in epochs
            ],
            "residual_offset_qc": measure_stack_offsets(merged, dates, city.aoi_bounds),
        },
    )
    return tuple(epochs)
