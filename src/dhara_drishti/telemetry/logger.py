"""Machine-readable pipeline event logs."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

LOGGER = logging.getLogger(__name__)


class TelemetryIOError(OSError):
    """A telemetry artifact could not be persisted."""


def log_event(
    event: str,
    module_id: str,
    stage: str,
    run_id: str,
    config_hash: str,
    *,
    path: Path | None = None,
    **fields,
) -> None:
    payload = json.dumps(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "module_id": module_id,
            "stage": stage,
            "run_id": run_id,
            "config_hash": config_hash,
            **fields,
        }
    )
    # Third-party libraries such as ISCE run logging.config.dictConfig with
    # disable_existing_loggers=True on import, disabling this module logger.
    if LOGGER.disabled:
        LOGGER.disabled = False
    if fields.get("incomplete_samples"):
        LOGGER.warning(payload)
    else:
        LOGGER.info(payload)
    if path is not None:
        try:
            with path.open("a", encoding="utf-8") as stream:
                stream.write(payload + "\n")
        except OSError as exc:
            raise TelemetryIOError(f"Could not append telemetry events to {path}") from exc
