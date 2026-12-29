import logging
import secrets
from collections.abc import Awaitable, Callable

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.responses import Response

from app.api import router
from app.config import settings
from app.database import SessionLocal
from app.evidence_api import router as evidence_router
from app.gmail_api import router as gmail_router
from app.import_api import router as import_router
from app.sync_api import router as sync_router
from app.sync_auth_api import router as sync_auth_router

if settings.deployment_mode != "local" and len(settings.api_token) < 32:
    raise RuntimeError("Hosted mode requires API_TOKEN of at least 32 characters")


async def authenticate(request: Request) -> None:
    if settings.api_token and not secrets.compare_digest(
        request.headers.get("authorization", ""), f"Bearer {settings.api_token}"
    ):
        raise HTTPException(401, "Authentication required")


app = FastAPI(
    title="Australia WHV Job Tracker",
    version="1.0.0",
    description="Single-user job tracking. Assessments are recorded evidence, not visa determinations.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(router, dependencies=[Depends(authenticate)])
app.include_router(import_router, dependencies=[Depends(authenticate)])
app.include_router(evidence_router, dependencies=[Depends(authenticate)])
app.include_router(gmail_router, dependencies=[Depends(authenticate)])
app.include_router(sync_router, dependencies=[Depends(authenticate)])
app.include_router(sync_auth_router, dependencies=[Depends(authenticate)])


@app.middleware("http")
async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        content_length = int(request.headers.get("content-length", "0") or "0")
    except ValueError:
        return JSONResponse(status_code=400, content={"detail": "Invalid content length"})
    if content_length > 1_000_000:
        return JSONResponse(status_code=413, content={"detail": "Request too large"})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health", include_in_schema=False)
def health() -> dict:
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.exception_handler(ValidationError)
@app.exception_handler(RequestValidationError)
async def invalid_input(_request: Request, error: Exception) -> JSONResponse:
    errors = error.errors() if isinstance(error, (ValidationError, RequestValidationError)) else []
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"field": ".".join(str(p) for p in item["loc"]), "message": item["msg"]}
                for item in errors
            ]
        },
    )


@app.exception_handler(IntegrityError)
async def conflict(_request: Request, _error: IntegrityError) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={"detail": "A related record is missing or this record already exists"},
    )


@app.exception_handler(Exception)
async def unexpected(_request: Request, error: Exception) -> JSONResponse:
    # Exceptions may contain upstream mailbox payloads, tokens or database values.
    logging.getLogger(__name__).error("Unexpected request failure (%s)", type(error).__name__)
    return JSONResponse(status_code=500, content={"detail": "Unexpected server error"})
