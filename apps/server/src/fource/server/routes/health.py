from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from fource.knowledge import NoScanner
from fource.server.deps import database_of, live_of, models_of, scanner_of, storage_of

router = APIRouter(prefix="/api", tags=["health"])


class Health(BaseModel):
    status: str
    database: str
    redis: str
    storage: str
    models: str
    scanner: str


@router.get("/health", response_model=Health, responses={503: {"model": Health}})
async def health(request: Request) -> JSONResponse:
    """503 when the database, a configured Redis or the file store can't be reached: without
    Redis the server refuses new sign-ins (ADR-0026), and without the file store no file can
    be kept or read (ADR-0044). "off" means no Redis, or no model server, is configured. The
    model server is reported but never answers 503 here: it is often stopped on purpose, and
    calls then fail on their own with model_unavailable (ADR-0045). The malware scanner is
    reported the same way: while it is down uploads still queue, and their jobs try again
    (ADR-0049)."""
    database = "ok" if await database_of(request).ping() else "unavailable"
    live = live_of(request)
    if live.backend == "memory":
        redis = "off"
    else:
        redis = "ok" if await live.ping() else "unavailable"
    storage = "ok" if await storage_of(request).ping() else "unavailable"
    gateway = models_of(request)
    if not gateway.configured:
        models = "off"
    else:
        models = "ok" if await gateway.ping() else "unavailable"
    malware = scanner_of(request)
    if isinstance(malware, NoScanner):
        scanner = "off"
    else:
        scanner = "ok" if await malware.ping() else "unavailable"
    ok = database == "ok" and redis != "unavailable" and storage == "ok"
    body = {
        "status": "ok" if ok else "unavailable",
        "database": database,
        "redis": redis,
        "storage": storage,
        "models": models,
        "scanner": scanner,
    }
    return JSONResponse(body, status_code=200 if ok else 503)
