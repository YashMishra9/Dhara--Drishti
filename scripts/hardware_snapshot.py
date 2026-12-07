"""Print the hardware and software inventory for this machine."""

import json
from pathlib import Path

from dhara_drishti.telemetry.manifest import hardware_snapshot

if __name__ == "__main__":
    print(json.dumps(hardware_snapshot(Path.cwd()), indent=2))
