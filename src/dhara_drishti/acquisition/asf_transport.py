"""Profile the burst2safe transport and SAFE assembly boundaries."""

import asyncio
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dhara_drishti.acquisition.dem import _expose_proj_gdal_env
from dhara_drishti.telemetry.profiler import CostLedger, profile_stage


def split_staging_available() -> bool:
    try:
        from aiohttp import StreamReader
        from burst2safe import download, safe, search, utils

        return hasattr(StreamReader, "total_raw_bytes") and all(
            callable(member)
            for member in (
                download.download_burst_url_async,
                download.get_url_dict,
                safe.Safe.create_safe,
                search.find_bursts,
                utils.get_burst_infos,
            )
        )
    except (AttributeError, ImportError):
        return False


class _MeasuredRequests:
    """Track encoded response body bytes as aiohttp receives them."""

    def __init__(self, session):
        self.session = session
        self.responses = []

    async def get(self, url):
        response = await self.session.get(url)
        self.responses.append(response)
        if response.status == 202 or response.status >= 400:
            response.close()
        return response

    def close(self) -> int:
        for response in self.responses:
            response.close()
        return sum(response.content.total_raw_bytes for response in self.responses)


async def _download_files(urls: dict, ledger: CostLedger) -> None:
    from aiohttp import BasicAuth, ClientSession
    from burst2safe.auth import (
        EARTHDATA_HOST,
        TOKEN_ENV_VAR,
        find_creds_in_env,
        find_creds_in_netrc,
    )
    from burst2safe.download import COOKIE_URL, download_burst_url_async

    token = os.getenv(TOKEN_ENV_VAR)
    authorization = None
    if not token:
        username, password = find_creds_in_netrc(EARTHDATA_HOST)
        if not (username and password):
            username, password = find_creds_in_env("EARTHDATA_USERNAME", "EARTHDATA_PASSWORD")
        if not (username and password):
            raise ValueError("Earthdata credentials are unavailable")
        authorization = BasicAuth(username, password).encode()

    async def earthdata_auth(request, handler):
        url = request.url
        if (
            authorization
            and url.scheme == "https"
            and url.host == EARTHDATA_HOST
            and url.port == 443
        ):
            request.headers["Authorization"] = authorization
        return await handler(request)

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with ClientSession(
        headers=headers, trust_env=True, middlewares=(earthdata_auth,)
    ) as session:
        async with session.get(COOKIE_URL) as response:
            response.raise_for_status()
        measured = _MeasuredRequests(session)
        tasks = {
            asyncio.create_task(download_burst_url_async(measured, url, path)): path
            for path, url in urls.items()
        }
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            ledger.record_transfer(measured.close())
            for task, path in tasks.items():
                if task.cancelled() or task.exception() is not None:
                    path.unlink(missing_ok=True)


def _transfer(bursts, ledger: CostLedger) -> None:
    from aiohttp import ClientResponseError
    from burst2safe.download import get_url_dict

    # Use a private event loop so this synchronous entry point also works in notebooks.
    with ThreadPoolExecutor(max_workers=1) as worker:
        for attempt in range(3):
            urls = get_url_dict(bursts)
            try:
                if urls:
                    worker.submit(asyncio.run, _download_files(urls, ledger)).result()
                if any(not path.is_file() or not path.stat().st_size for path in urls):
                    raise ValueError("Missing or empty burst payload")
                return
            except ClientResponseError as exc:
                if exc.status in (401, 403):
                    raise RuntimeError(
                        f"ASF burst access denied (HTTP {exc.status}). Check Earthdata credentials, "
                        "ASF Data Access authorization, and the ASF EULA"
                    ) from None
                if 400 <= exc.status < 500 or attempt == 2:
                    raise RuntimeError(f"ASF burst transfer failed (HTTP {exc.status})") from None
            except Exception as exc:
                if attempt == 2:
                    raise RuntimeError(
                        f"ASF burst transfer failed after three attempts ({type(exc).__name__})"
                    ) from None
            # Keep complete members across the outer retry and discard empty members.
            for path in urls:
                if path.is_file() and not path.stat().st_size:
                    path.unlink()
            time.sleep(2**attempt)


def assemble_safe(granules: tuple[str, ...], target: Path, ledger: CostLedger, validate) -> Path:
    _expose_proj_gdal_env()
    try:
        from osgeo import gdal, osr  # type: ignore

        proj_dir = Path(sys.prefix) / "share" / "proj"
        gdal_dir = Path(sys.prefix) / "share" / "gdal"
        if proj_dir.is_dir():
            osr.SetPROJSearchPaths([str(proj_dir)])
        if gdal_dir.is_dir():
            gdal.SetConfigOption("GDAL_DATA", str(gdal_dir))
    except ImportError:
        pass
    from burst2safe.safe import Safe
    from burst2safe.search import find_bursts
    from burst2safe.utils import get_burst_infos

    scratch = target.parent / "burst_payloads"
    scratch.mkdir()

    # Resolve exact granule IDs and use the same assembler as the burst2safe CLI.
    with profile_stage(
        "resolve_asf_bursts",
        target,
        ledger,
        module_id="MOD-03",
        kind="detail",
        scratch_dir=target.parent,
    ):
        try:
            bursts = get_burst_infos(find_bursts(granules=granules), scratch)
            Safe.check_group_validity(bursts)
        except Exception as exc:
            raise RuntimeError(
                f"Could not resolve the ASF burst group ({type(exc).__name__})"
            ) from None
    with profile_stage(
        "download_asf_bursts",
        target,
        ledger,
        module_id="MOD-03",
        kind="download",
        scratch_dir=target.parent,
    ):
        _transfer(bursts, ledger)
    with profile_stage(
        "assemble_burst_safe",
        target,
        ledger,
        module_id="MOD-03",
        kind="repackaging",
        scratch_dir=target.parent,
    ):
        for burst in bursts:
            burst.add_shape_info()
            burst.add_start_stop_utc()
        safe = Safe(bursts, False, target)
        product = safe.create_safe()
        validate(product)
        safe.cleanup()
        return product
