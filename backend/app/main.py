import contextlib
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import audit, ratelimit
from app.auth.hashing import hash_password
from app.auth.routes import router as auth_router
from app.config import settings
from app.database import SessionLocal
from app.engine import EngineError
from app.errors import AppError, error_body
from app.migrate import ensure_schema
from app.models import User
from app.routes.admin import router as admin_router
from app.routes.analyses import router as analyses_router
from app.routes.preferences import router as preferences_router
from app.routes.sample import router as sample_router
from app.routes.upload import router as upload_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")  # no-op if the host already set logging up
logger = logging.getLogger("dipdetective")


def seed_demo_user() -> None:
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email == settings.demo_email)):
            db.add(User(email=settings.demo_email, password_hash=hash_password(settings.demo_password)))
            db.commit()


def tidy_database() -> None:
    """Housekeeping at start-up: forget old audit lines and lock the SQLite file to its owner."""
    with SessionLocal() as db:
        audit.purge_old(db, settings.audit_keep_days)
        db.commit()
    if settings.database_url.startswith("sqlite:///"):
        path = Path(settings.database_url.removeprefix("sqlite:///"))
        if path.exists():
            with contextlib.suppress(OSError):
                path.chmod(0o600)  # no other account on the machine may read it


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema()
    tidy_database()
    if settings.seed_demo_user:
        seed_demo_user()
    yield


app = FastAPI(
    title="DipDetective API",
    version="1.2.0",
    debug=False,  # never show stack traces to a visitor
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",  # no public API explorer in production
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)


def _json(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(error_body(code, message), status_code=status)


@app.exception_handler(AppError)
async def on_app_error(request: Request, exc: AppError):
    response = _json(exc.status, exc.code, exc.message)
    if exc.status == 429:
        response.headers["Retry-After"] = str(settings.rate_limit_window)
    if exc.status in (403, 429):  # the signs of probing and abuse, for whoever reads the server log
        logger.warning("%s %s %s from %s on %s", exc.status, exc.code, request.method, audit.client_ip(request), request.url.path)
    return response


@app.exception_handler(EngineError)
async def on_engine_error(_request: Request, exc: EngineError):
    return _json(exc.status, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def on_validation_error(_request: Request, exc: RequestValidationError):
    """Turn pydantic's technical messages into plain sentences. Never echo raw input back."""
    err = exc.errors()[0] if exc.errors() else {}
    field = str(err["loc"][-1]) if err.get("loc") else "request"
    kind, msg = err.get("type", ""), str(err.get("msg", ""))
    if kind == "json_invalid":
        text = "The request body is not valid JSON."
    elif kind == "missing" and field == "file":
        text = "Choose a CSV file to upload."
    elif kind == "missing":
        text = f"Missing required field: {field}."
    elif kind == "value_error" and msg.startswith("Value error, "):
        text = msg[len("Value error, "):]  # these sentences are our own
    elif kind in ("literal_error", "enum"):
        text = f"Choose one of the allowed options for {field}."
    elif kind.startswith("date"):
        text = f"Enter {field} as a date like 2026-10-31."
    elif kind == "extra_forbidden":
        text = f"{field} is not a setting you can change."
    else:
        text = f"Check the value for {field} and try again."
    return _json(422, "validation_error", text)


@app.exception_handler(StarletteHTTPException)
async def on_http_error(_request: Request, exc: StarletteHTTPException):
    known = {404: ("not_found", "Nothing lives at this address. Open the app at http://localhost:5173."),
             405: ("method_not_allowed", "That action is not allowed here.")}
    code, message = known.get(exc.status_code, ("http_error", "Something went wrong with that request."))
    return _json(exc.status_code, code, message)


@app.middleware("http")
async def catch_unexpected(request: Request, call_next):
    """Last resort: log the real error, show a plain message. Sits inside CORS so the browser can read it."""
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return _json(500, "server_error", "Something went wrong on our side. Please try again.")


@app.middleware("http")
async def limit_every_caller(request: Request, call_next):
    """One ceiling for everything an address can do, before any work is spent on it."""
    if request.method != "OPTIONS" and request.url.path.startswith("/api/"):
        try:
            ratelimit.hit("global", audit.client_ip(request), settings.global_rate_limit, 60)
        except AppError as exc:
            logger.warning("429 global_limit from %s on %s", audit.client_ip(request), request.url.path)
            response = _json(exc.status, exc.code, exc.message)
            response.headers["Retry-After"] = "60"
            return response
    return await call_next(request)


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    """Refuse oversized bodies before reading them."""
    if "chunked" in request.headers.get("transfer-encoding", "").lower():
        # A streamed body has no length to check up front, and the upload parser would spool all of it to disk.
        return _json(411, "length_required", "Send the request with a Content-Length header.")
    declared = request.headers.get("content-length", "")
    if declared.isdigit():
        cap = settings.max_upload_bytes + 64 * 1024 if request.url.path == "/api/uploads" else settings.max_json_bytes
        if int(declared) > cap:
            return _json(413, "request_too_large", "That request is too large.")
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    h = response.headers
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "no-referrer"
    h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    h["Cross-Origin-Opener-Policy"] = "same-origin"
    h["X-Permitted-Cross-Domain-Policies"] = "none"
    if request.url.path.startswith("/api/"):
        h["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if "cache-control" not in h:
            h["Cache-Control"] = "no-store"  # private data never sits in shared caches
    if settings.is_production:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


if settings.allowed_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

app.add_middleware(  # added last, so it is the outermost layer and also covers error responses
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "If-None-Match"],
    expose_headers=["ETag"],
)

app.include_router(auth_router)
app.include_router(upload_router)
app.include_router(analyses_router)
app.include_router(sample_router)
app.include_router(preferences_router)
app.include_router(admin_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
