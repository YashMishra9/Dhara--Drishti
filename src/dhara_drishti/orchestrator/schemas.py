"""Shared result and telemetry contract for single runs and sweeps."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from dhara_drishti.telemetry.profiler import CostLedger

if TYPE_CHECKING:
    from dhara_drishti.deformation.velocity import DeformationProductManifest


@dataclass(frozen=True)
class ExperimentRunResult:
    run_id: str
    city_id: str
    experiment_id: str
    config_hash: str
    status: Literal["COMPLETED", "FAILED"]
    cache_state: Literal["cold", "warm_coreg"]
    cost_ledger: CostLedger
    deformation_manifest: "DeformationProductManifest | None"
    run_summary_path: Path
    held_constant: dict
    failed_stage: str | None = None
    error_message: str | None = None

    @property
    def work_dir(self) -> Path:
        return self.run_summary_path.parent
