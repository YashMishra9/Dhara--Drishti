"""Sample resource usage across the current process and its children."""

from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Thread
from time import perf_counter
from typing import Protocol

import psutil

from .logger import LOGGER, log_event


@dataclass
class StageMetrics:
    stage_name: str
    module_id: str
    kind: str
    wall_sec: float = 0.0
    cpu_sec: float = 0.0
    peak_rss_bytes: int = 0
    peak_disk_bytes: int = 0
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

    @property
    def download_time_sec(self) -> float:
        return sum(stage.wall_sec for stage in self.stages if stage.kind == "download")

    @property
    def compute_wall_sec(self) -> float:
        return sum(stage.wall_sec for stage in self.stages if stage.kind == "compute")

    @property
    def stage_wall_sec(self) -> dict[str, float]:
        stages = Counter()
        for stage in self.stages:
            stages[stage.stage_name] += stage.wall_sec
        return dict(stages)

    @property
    def peak_rss_gb(self) -> float:
        return max((stage.peak_rss_bytes for stage in self.stages), default=0) / 1e9

    @property
    def peak_scratch_gb(self) -> float:
        return max((stage.peak_disk_bytes for stage in self.stages), default=0) / 1e9


def directory_bytes(path: Path) -> int:
    return sum(
        file.stat().st_size for file in path.rglob("*") if file.is_file() and not file.is_symlink()
    )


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
):
    if module_id is None:
        module_id = "MOD-06" if stage_name == "inversion_velocity" else "MOD-05"
        kind = "detail"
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
        try:
            for child in [process, *process.children(recursive=True)]:
                try:
                    identity = (child.pid, child.create_time())
                    cpu = child.cpu_times()
                    rss += child.memory_info().rss
                    cpu_end[identity] = cpu.user + cpu.system
                    if initial:
                        cpu_start[identity] = cpu_end[identity]
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    metrics.incomplete_samples += 1
            metrics.peak_rss_bytes = max(metrics.peak_rss_bytes, rss)
            metrics.peak_disk_bytes = max(metrics.peak_disk_bytes, directory_bytes(Path(work_dir)))
        except (psutil.Error, OSError):
            metrics.incomplete_samples += 1

    def monitor():
        while not stop.wait(0.1):
            sample()

    sample(initial=True)
    worker = Thread(target=monitor, daemon=True)
    log_event("started", module_id, stage_name, ledger.run_id, ledger.config_hash)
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
        metrics.cpu_sec = sum(
            max(0.0, end - cpu_start.get(pid, 0.0)) for pid, end in cpu_end.items()
        )
        ledger.stages.append(metrics)
        if metrics.incomplete_samples:
            LOGGER.warning(
                "Incomplete samples for %s/%s: %s",
                ledger.run_id,
                stage_name,
                metrics.incomplete_samples,
            )
        log_event(metrics.status.lower(), module_id, stage_name, ledger.run_id, ledger.config_hash)
