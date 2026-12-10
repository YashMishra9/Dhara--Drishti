"""Sample resource usage across the current process and its children."""

from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from os import walk
from pathlib import Path
from threading import Event, Thread
from time import perf_counter
from typing import Protocol

import psutil

from .logger import log_event


@dataclass
class StageMetrics:
    stage_name: str
    module_id: str
    kind: str
    wall_sec: float = 0.0
    cpu_sec: float | None = None
    peak_rss_bytes: int | None = None
    peak_disk_bytes: int | None = None
    peak_raw_bytes: int | None = None
    peak_retained_bytes: int | None = None
    transferred_bytes: int | None = None
    status: str = "FAILED"
    incomplete_samples: int = 0


@dataclass
class CostLedger:
    run_id: str
    config_hash: str
    hardware_snapshot: dict = field(default_factory=dict)
    stages: list[StageMetrics] = field(default_factory=list)
    raw_download_gb: float | None = 0.0
    retained_output_gb: float = 0.0
    cloud_credits_or_cost: float = 0.0
    event_path: Path | None = None
    raw_dir: Path | None = None
    scratch_dirs: tuple[Path, ...] | None = None
    retained_dir: Path | None = None
    cache_state: str = "cold"
    verified_coreg_source: str | None = None
    transfer_bytes: int | None = None

    def record_transfer(self, byte_count: int) -> None:
        if type(byte_count) is not int or byte_count < 0:
            raise ValueError("Transfer byte count must be a non-negative integer")
        if self.raw_download_gb is None:
            raise ValueError("Cannot add measured transfers to an unknown transport total")
        self.transfer_bytes = (self.transfer_bytes or 0) + byte_count
        self.raw_download_gb = self.transfer_bytes / 1e9

    def record_verified_coreg(self, path: Path) -> None:
        self.verified_coreg_source = str(path.resolve())
        self.cache_state = "warm_coreg"

    @property
    def combined_staging_sec(self) -> float:
        return sum(stage.wall_sec for stage in self.stages if stage.kind == "combined_staging")

    @property
    def repackaging_wall_sec(self) -> float:
        return sum(stage.wall_sec for stage in self.stages if stage.kind == "repackaging")

    @property
    def download_bytes(self) -> int | None:
        return None if self.raw_download_gb is None else (self.transfer_bytes or 0)

    @property
    def transfer_repackaging_separated(self) -> bool:
        return all(stage.kind != "combined_staging" for stage in self.stages)

    @property
    def raw_staged_gb(self) -> float | None:
        return _peak_gb(stage.peak_raw_bytes for stage in self.stages)

    @property
    def download_time_sec(self) -> float | None:
        if not self.transfer_repackaging_separated:
            return None
        return sum(stage.wall_sec for stage in self.stages if stage.kind == "download")

    @property
    def compute_wall_sec(self) -> float:
        return sum(
            stage.wall_sec for stage in self.stages if stage.kind in ("compute", "repackaging")
        )

    @property
    def stage_wall_sec(self) -> dict[str, float]:
        stages = Counter()
        for stage in self.stages:
            stages[stage.stage_name] += stage.wall_sec
        return dict(stages)

    @property
    def peak_rss_gb(self) -> float | None:
        return _peak_gb(stage.peak_rss_bytes for stage in self.stages)

    @property
    def peak_scratch_gb(self) -> float | None:
        return _peak_gb(stage.peak_disk_bytes for stage in self.stages)


def _peak_gb(values) -> float | None:
    observed = [value for value in values if value is not None]
    return max(observed) / 1e9 if observed else None


def distinct_file_bytes(paths) -> int:
    return sum(path.stat().st_size for path in {Path(value).resolve() for value in paths})


def directory_bytes(path: Path, *, exclude: Path | None = None) -> int:
    def report(error: OSError) -> None:
        if not isinstance(error, FileNotFoundError) or Path(error.filename) != path:
            raise error

    size = 0
    excluded = exclude.absolute() if exclude is not None else None
    for root, directories, files in walk(path, onerror=report):
        directory = Path(root)
        if excluded is not None and directory.absolute() == excluded.parent:
            if excluded.name in directories:
                directories.remove(excluded.name)
        size += sum(
            entry.stat().st_size
            for name in files
            if not (entry := directory / name).is_symlink() and entry.is_file()
        )
    return size


class WallClockLedger(Protocol):
    def record_stage(self, stage_name: str, wall_sec: float, work_dir: Path) -> None: ...


@contextmanager
def profile_stage(
    stage_name: str,
    work_dir: Path,
    ledger: CostLedger | WallClockLedger | None,
    *,
    module_id: str | None = None,
    kind: str = "compute",
    scratch_dir: Path | None = None,
):
    if module_id is None:
        module_id = "MOD-06" if stage_name == "inversion_velocity" else "MOD-05"
        kind = "detail"
    if kind not in ("compute", "detail", "download", "repackaging", "combined_staging"):
        raise ValueError(f"Unknown telemetry stage kind: {kind}")
    metrics = StageMetrics(stage_name, module_id, kind)
    if ledger is None:
        yield metrics
        return

    if not isinstance(ledger, CostLedger):
        start = perf_counter()
        try:
            yield metrics
            metrics.status = "COMPLETED"
        finally:
            metrics.wall_sec = perf_counter() - start
            ledger.record_stage(stage_name=stage_name, wall_sec=metrics.wall_sec, work_dir=work_dir)
        return

    process = psutil.Process()
    stop = Event()
    cpu_start = {}
    cpu_end = {}

    def sample(initial=False):
        rss = 0
        rss_observed = False
        try:
            processes = [process, *process.children(recursive=True)]
        except psutil.Error:
            metrics.incomplete_samples += 1
            processes = [process]
        for child in processes:
            try:
                identity = (child.pid, child.create_time())
                cpu = child.cpu_times()
                cpu_end[identity] = cpu.user + cpu.system
                if initial:
                    cpu_start[identity] = cpu_end[identity]
                rss += child.memory_info().rss
                rss_observed = True
            except psutil.Error:
                metrics.incomplete_samples += 1
        if rss_observed:
            metrics.peak_rss_bytes = max(metrics.peak_rss_bytes or 0, rss)
        scratch = (Path(work_dir),) if ledger.scratch_dirs is None else ledger.scratch_dirs
        if scratch_dir is not None and scratch_dir not in scratch:
            scratch = (*scratch, scratch_dir)
        for field_name, roots in (
            ("peak_disk_bytes", scratch),
            ("peak_raw_bytes", (ledger.raw_dir,) if ledger.raw_dir is not None else None),
            (
                "peak_retained_bytes",
                (ledger.retained_dir,) if ledger.retained_dir is not None else None,
            ),
        ):
            if roots is not None:
                try:
                    exclude = scratch_dir if field_name == "peak_raw_bytes" else None
                    size = sum(directory_bytes(root, exclude=exclude) for root in roots)
                    setattr(metrics, field_name, max(getattr(metrics, field_name) or 0, size))
                except OSError:
                    metrics.incomplete_samples += 1

    def monitor():
        while not stop.wait(0.1):
            sample()

    sample(initial=True)
    transfer_start = ledger.transfer_bytes or 0
    worker = Thread(target=monitor, daemon=True)
    log_event(
        "started",
        module_id,
        stage_name,
        ledger.run_id,
        ledger.config_hash,
        path=ledger.event_path,
        kind=kind,
        cache_state=ledger.cache_state,
    )
    start = perf_counter()
    worker.start()
    try:
        yield metrics
        metrics.status = "COMPLETED"
    finally:
        metrics.wall_sec = perf_counter() - start
        stop.set()
        worker.join()
        sample()
        if cpu_end:
            metrics.cpu_sec = sum(
                max(0.0, end - cpu_start.get(pid, 0.0)) for pid, end in cpu_end.items()
            )
        if kind == "download" and ledger.transfer_bytes is not None:
            metrics.transferred_bytes = ledger.transfer_bytes - transfer_start
        ledger.stages.append(metrics)
        log_event(
            metrics.status.lower(),
            module_id,
            stage_name,
            ledger.run_id,
            ledger.config_hash,
            path=ledger.event_path,
            kind=kind,
            cache_state=ledger.cache_state,
            incomplete_samples=metrics.incomplete_samples,
        )
