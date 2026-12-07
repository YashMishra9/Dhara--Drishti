"""CLI entrypoint to inspect workstream module readiness and INT-1..INT-4 status."""

from __future__ import annotations

import json

from dhara_drishti.integration.checkpoints import (
    inspect_workstream_availability,
    verify_int1_staging,
    verify_int2_baseline,
    verify_int3_sweeps_and_gates,
)


def main() -> int:
    payload = {
        "module_availability": inspect_workstream_availability(),
        "int1": verify_int1_staging().to_dict(),
        "int2": verify_int2_baseline().to_dict(),
        "int3": verify_int3_sweeps_and_gates().to_dict(),
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

