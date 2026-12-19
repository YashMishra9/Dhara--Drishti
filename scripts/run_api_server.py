"""Start the optional local FastAPI server for Dhara-Drishti data & job routes."""

from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--proxy-headers",
        action="store_true",
        help="Trust forwarded proto/host headers behind a reverse TLS proxy.",
    )
    args = parser.parse_args()

    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            "uvicorn is required. Install optional extra: pip install -e .[api]"
        ) from exc

    from dhara_drishti.api.app import create_app

    app = create_app()
    uvicorn.run(
        app, host=args.host, port=args.port, proxy_headers=args.proxy_headers, access_log=False
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
