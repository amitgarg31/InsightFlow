import time

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from apps.api.errors import install_exception_handlers
from apps.api.routers import auth, documents, orgs, qa, reports, research
from packages.core.config import settings
from packages.core.logging import setup_logging
from packages.core.middleware import CorrelationIdMiddleware
from packages.core.rate_limit import check_api_rate_limit
from packages.observability.metrics import REQUEST_COUNT, REQUEST_LATENCY
from packages.observability.tracing import instrument_fastapi, setup_tracing

setup_logging()
setup_tracing()
app = FastAPI(title="InsightFlow API", version="0.1.0")
app.add_middleware(CorrelationIdMiddleware)
install_exception_handlers(app)
instrument_fastapi(app)


@app.middleware("http")
async def metrics_and_rate_limit(request: Request, call_next):
    started = time.perf_counter()
    user = request.headers.get("X-User-Id")
    if user:
        await check_api_rate_limit(user)
    response = await call_next(request)
    elapsed = time.perf_counter() - started
    path = request.url.path
    REQUEST_COUNT.labels(method=request.method, path=path, status=str(response.status_code)).inc()
    REQUEST_LATENCY.labels(method=request.method, path=path).observe(elapsed)
    return response


@app.get("/health")
async def health() -> dict:
    return {"ok": True, "env": settings.app_env}


@app.get("/metrics")
async def metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest().decode("utf-8"), media_type=CONTENT_TYPE_LATEST)


app.include_router(auth.router, prefix="/v1")
app.include_router(orgs.router, prefix="/v1")
app.include_router(research.router, prefix="/v1")
app.include_router(documents.router, prefix="/v1")
app.include_router(reports.router, prefix="/v1")
app.include_router(qa.router, prefix="/v1")
