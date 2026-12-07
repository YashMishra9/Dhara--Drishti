"""Machine-readable pipeline event logs."""

import json
import logging
from datetime import datetime, timezone

LOGGER = logging.getLogger(__name__)


def log_event(event: str, module_id: str, stage: str, run_id: str, config_hash: str) -> None:
    LOGGER.info(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "module_id": module_id,
                "stage": stage,
                "run_id": run_id,
                "config_hash": config_hash,
            }
        )
    )
