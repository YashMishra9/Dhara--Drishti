"""Test one authenticated ASF burst and SAFE assembly without printing auth details."""

import argparse
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from dhara_drishti.acquisition.burst_staging import BURST_ID, earthdata_configured, repackage
from dhara_drishti.telemetry.profiler import directory_bytes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("granule", help="One exact ASF Sentinel-1 co-polarized IW burst ID")
    parser.add_argument("--timeout", type=int, default=300, help="Seconds allowed for each attempt")
    args = parser.parse_args()
    if BURST_ID.fullmatch(args.granule) is None or args.timeout < 1:
        parser.error("Provide a valid burst granule ID and positive timeout")
    executable = shutil.which("burst2safe")
    if executable is None or not earthdata_configured():
        parser.error("Install burst2safe and configure Earthdata credentials in WSL2")
    try:
        with TemporaryDirectory(prefix="dhara-asf-smoke-") as temporary:
            product = repackage(executable, (args.granule,), Path(temporary), timeout=args.timeout)
            print(f"Validated {product.name} ({directory_bytes(product)} SAFE bytes)")
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
