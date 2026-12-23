"""Optional FastAPI HTTP transport exposing verified EO data and guarded MOD-07 jobs."""

import logging
import os
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from dhara_drishti.config import ConfigValidationError

from .geometry import GeoJsonValidationError
from .jobs import JobConflictError, JobNotFoundError, JobUnauthorizedError, ProcessingJobManager
from .service import ApiDataError, ApiNotFoundError, DharaDataService


class _IpRateLimiter:
    """Lightweight sliding-window limiter suitable for single-node CPU deployments."""

    def __init__(self, max_requests: int = 120, window_sec: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_sec
        if len(self._hits) >= 8192 and key not in self._hits:
            self._hits = defaultdict(
                list, {k: v for k, v in self._hits.items() if v and v[-1] > cutoff}
            )
            if len(self._hits) >= 8192:
                return False, 60
        recent = [ts for ts in self._hits[key] if ts > cutoff]
        if len(recent) >= self.max_requests:
            self._hits[key] = recent
            retry = max(1, int(self.window_sec - (now - recent[0])) + 1)
            return False, retry
        recent.append(now)
        self._hits[key] = recent
        return True, 0


def create_app(
    repo_root: Path | None = None,
    *,
    data_service: DharaDataService | None = None,
    job_manager: ProcessingJobManager | None = None,
    runner_token: str | None = None,
    rate_limit_per_min: int = 120,
) -> Any:
    """Build a configured FastAPI app without making FastAPI a hard package import requirement."""
    try:
        from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
        from fastapi.exceptions import RequestValidationError
        from fastapi.middleware.cors import CORSMiddleware
        from fastapi.responses import FileResponse, JSONResponse
        from pydantic import BaseModel, Field
    except ImportError as exc:  # pragma: no cover - guarded optional extra [api]
        raise RuntimeError(
            "FastAPI server dependencies missing. Install optional extra `pip install -e .[api]`."
        ) from exc

    service = data_service or DharaDataService(repo_root=repo_root)
    if os.getenv("DHARA_REQUIRE_NATIVE") == "1":
        service.verify_native()
    jobs = job_manager or ProcessingJobManager(
        repo_root=service.repo_root,
        runner_token=runner_token,
        jobs_root=os.getenv("DHARA_JOBS_ROOT"),
    )
    limiter = _IpRateLimiter(max_requests=rate_limit_per_min, window_sec=60.0)

    class AreaAnalysisRequest(BaseModel):
        model_config = {"extra": "forbid", "strict": True}
        city_id: str = Field(default="delhi_ncr", min_length=1, max_length=64)
        geometry: dict[str, Any]

    class ReportRequest(BaseModel):
        model_config = {"extra": "forbid", "strict": True}
        city_id: str = Field(default="delhi_ncr", min_length=1, max_length=64)
        geometry: dict[str, Any] | None = None
        area_id: str | None = Field(default=None, max_length=128)
        title: str | None = Field(default=None, max_length=160)
        language: str = Field(default="en", pattern="^(en|hi)$")
        format: str = Field(default="json", pattern="^(json|markdown|html|csv|pdf)$")

    class JobPreflightRequest(BaseModel):
        model_config = {"extra": "forbid", "strict": True}
        city_id: str = Field(default="delhi_ncr", min_length=1, max_length=64)
        experiment_id: str = Field(default="baseline_b0", min_length=1, max_length=64)
        overrides: dict[str, Any] | None = None
        input_manifest: str | None = Field(default=None, max_length=256)

    class JobSubmitRequest(JobPreflightRequest):
        expected_config_hash: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
        expected_input_sha256: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
        idempotency_key: str | None = Field(default=None, max_length=128)
        force_cold_cache: bool = False
        dry_run: bool = False

    app = FastAPI(
        title="Dhara-Drishti EO & Processing API",
        version="1.0.0",
        description=(
            "Read-only relative LOS API backed by archived city B0 "
            "outputs, plus token-guarded MOD-07 CPU processing control."
        ),
        docs_url="/api/v1/docs",
        openapi_url="/api/v1/openapi.json",
    )

    cors_raw = os.getenv(
        "DHARA_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,https://dhara-drishti-taupe.vercel.app",
    )
    cors_origins = [o.strip() for o in cors_raw.split(",") if o.strip()]
    if "*" in cors_origins:
        raise ValueError("Explicit viewer origins required")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        # Do not reflect rejected configuration values, paths or credentials.
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "code": "VALIDATION_ERROR",
                    "error": "Invalid request fields. Check the API schema.",
                }
            },
        )

    class RequestLimit:
        """Mirror Caddy's body limit on direct local API connections, including chunks."""

        def __init__(self, app):
            self.app = app

        async def __call__(self, scope, receive, send):
            size = 0

            async def limited_receive():
                nonlocal size
                message = await receive()
                size += len(message.get("body", b""))
                if size > 1_000_000:
                    raise HTTPException(413, detail={"code": "PAYLOAD_TOO_LARGE"})
                return message

            await self.app(scope, limited_receive if scope["type"] == "http" else receive, send)

    app.add_middleware(RequestLimit)

    @app.middleware("http")
    async def security_and_rate_limit(request: Request, call_next):
        client_host = request.client.host if request.client else "local"
        allowed, retry = limiter.check(client_host)
        started = time.monotonic()
        try:
            if allowed:
                response = await call_next(request)
            else:
                response = JSONResponse(
                    status_code=429,
                    content={"code": "RATE_LIMITED", "error": f"Retry in {retry}s."},
                    headers={"Retry-After": str(retry)},
                )
        except Exception:
            response = JSONResponse(status_code=500, content={"code": "INTERNAL_ERROR"})
        if response.status_code >= 500:
            logging.getLogger("uvicorn.error").error(
                "dhara_api_error status=%d route=%s duration_ms=%d",
                response.status_code,
                getattr(request.scope.get("route"), "path", "unknown"),
                1000 * (time.monotonic() - started),
            )
        if (
            request.method == "POST"
            or request.url.path.startswith("/api/v1/jobs")
            or response.status_code >= 400
        ):
            response.headers["Cache-Control"] = "no-store"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Keep browser error handling available even for early rejections.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After"],
    )

    def _raise_http(exc: Exception) -> None:
        if isinstance(exc, JobUnauthorizedError):
            raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "error": str(exc)})
        if isinstance(exc, OSError):
            raise HTTPException(503, detail={"code": "UNAVAILABLE", "error": "Data unavailable."})
        if isinstance(exc, (ApiNotFoundError, JobNotFoundError)):
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "error": str(exc)})
        if isinstance(exc, (GeoJsonValidationError, ConfigValidationError, ApiDataError)):
            raise HTTPException(
                status_code=422, detail={"code": "VALIDATION_ERROR", "error": str(exc)}
            )
        if isinstance(exc, JobConflictError):
            raise HTTPException(status_code=409, detail={"code": "CONFLICT", "error": str(exc)})
        raise HTTPException(
            status_code=500, detail={"code": "INTERNAL_ERROR", "error": "Unexpected service error."}
        )

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        return service.get_health()

    @app.get("/api/v1/ready")
    def ready(response: Response) -> dict[str, str]:
        response.headers["Cache-Control"] = "no-store"
        try:
            service.check_ready()
        except Exception:
            response.status_code = 503
            return {"status": "unavailable"}
        return {"status": "ready"}

    @app.get("/api/v1/cities")
    def cities() -> dict[str, Any]:
        return service.list_cities()

    @app.get("/api/v1/cities/{city_id}/summary")
    def city_summary(city_id: str) -> dict[str, Any]:
        try:
            return service.get_city_summary(city_id)
        except Exception as exc:
            _raise_http(exc)

    @app.get("/api/v1/deformation")
    def deformation(city_id: str = Query(default="delhi_ncr")) -> dict[str, Any]:
        try:
            return service.get_deformation(city_id)
        except Exception as exc:
            _raise_http(exc)

    @app.get("/api/v1/hotspots")
    def hotspots(
        city_id: str = Query(default="delhi_ncr"),
        sign: str | None = Query(default=None),
    ) -> dict[str, Any]:
        try:
            return service.get_hotspots(city_id, sign=sign)
        except Exception as exc:
            _raise_http(exc)

    @app.get("/api/v1/timeseries")
    def timeseries(
        city_id: str = Query(default="delhi_ncr"),
        area_id: str | None = Query(default=None),
    ) -> dict[str, Any]:
        try:
            return service.get_timeseries(city_id, area_id=area_id)
        except Exception as exc:
            _raise_http(exc)

    @app.get("/api/v1/experiments")
    def experiments(
        scope: str | None = Query(default=None),
        verdict: str | None = Query(default=None),
    ) -> dict[str, Any]:
        return service.get_experiments(scope=scope, gate_verdict=verdict)

    @app.post("/api/v1/area-analysis")
    def area_analysis(req: AreaAnalysisRequest) -> dict[str, Any]:
        try:
            return service.analyze_area(req.geometry, city_id=req.city_id)
        except Exception as exc:
            _raise_http(exc)

    @app.post("/api/v1/reports")
    def reports(req: ReportRequest) -> Any:
        try:
            media_type, payload = service.build_area_report(
                city_id=req.city_id,
                geometry_payload=req.geometry,
                area_id=req.area_id,
                title=req.title,
                language=req.language,
                report_format=req.format,
            )
            if req.format == "json":
                return payload
            if req.format == "pdf":
                return Response(
                    content=bytes(payload),
                    media_type=media_type,
                    headers={
                        "Content-Disposition": f'attachment; filename="dhara-selection-brief-{req.city_id}.pdf"'
                    },
                )
            return Response(content=str(payload), media_type=media_type)
        except Exception as exc:
            _raise_http(exc)

    @app.post("/api/v1/jobs/preflight")
    def jobs_preflight(
        req: JobPreflightRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        try:
            jobs.authorize(authorization)
            return jobs.preflight_job(
                city_id=req.city_id,
                experiment_id=req.experiment_id,
                overrides=req.overrides,
                input_manifest=req.input_manifest,
            )
        except Exception as exc:
            _raise_http(exc)

    @app.get("/api/v1/jobs")
    def list_jobs(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        try:
            jobs.authorize(authorization)
            items = jobs.list_jobs()
            return {"count": len(items), "jobs": items}
        except Exception as exc:
            _raise_http(exc)

    @app.post("/api/v1/jobs", status_code=201)
    def submit_job(
        req: JobSubmitRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        try:
            jobs.authorize(authorization)
            return jobs.submit_job(
                city_id=req.city_id,
                experiment_id=req.experiment_id,
                overrides=req.overrides,
                input_manifest=req.input_manifest,
                idempotency_key=req.idempotency_key,
                expected_config_hash=req.expected_config_hash,
                expected_input_sha256=req.expected_input_sha256,
                force_cold_cache=req.force_cold_cache,
                dry_run=req.dry_run,
            )
        except Exception as exc:
            _raise_http(exc)

    @app.get("/api/v1/jobs/{job_id}")
    def get_job(job_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        try:
            jobs.authorize(authorization)
            return jobs.get_job(job_id)
        except Exception as exc:
            _raise_http(exc)

    @app.get("/api/v1/jobs/{job_id}/artifacts/{key}")
    def download_job_artifact(
        job_id: str, key: str, authorization: str | None = Header(default=None)
    ):
        try:
            jobs.authorize(authorization)
            return FileResponse(
                jobs.artifact(job_id, key),
                filename=f"{job_id}-los.npz",
                headers={"Cache-Control": "no-store"},
            )
        except Exception as exc:
            _raise_http(exc)

    @app.post("/api/v1/jobs/{job_id}/cancel")
    def cancel_job(job_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        try:
            jobs.authorize(authorization)
            return jobs.cancel_job(job_id)
        except Exception as exc:
            _raise_http(exc)

    @app.post("/api/v1/jobs/{job_id}/resume", status_code=201)
    def resume_job(job_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        try:
            jobs.authorize(authorization)
            if os.getenv("DHARA_DRY_RUN_ONLY") == "1":
                raise JobUnauthorizedError("Resume disabled on this host.")
            return jobs.resume_job(job_id)
        except Exception as exc:
            _raise_http(exc)

    return app
