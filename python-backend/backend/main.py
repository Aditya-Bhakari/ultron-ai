"""FastAPI entry point for PROJECT ULTRON."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.routes import auth, chat, documents, memory, models, projects, system, tasks
from config.settings import settings
from database.db import db
from memory.seed_profile import seed_initial_data
from security.ratelimit import SlidingWindowRateLimiter

rate_limiter = SlidingWindowRateLimiter(limit_per_minute=settings.rate_limit_per_min)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_schema()
    seed_initial_data()
    settings.documents_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="PROJECT ULTRON",
    description="Personal AI Assistant API — built for Aditya Rajendra Bhakari",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path != "/api/health":
        client_ip = request.client.host if request.client else "local"
        allowed, retry_after = rate_limiter.allow(client_ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": f"Rate limit exceeded. Retry in {retry_after}s."},
                headers={"Retry-After": str(retry_after)},
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "font-src 'self' data:; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none';"
    )
    return response


# Register modular API routers
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(models.router)
app.include_router(memory.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(documents.router)
app.include_router(system.router)

# Serve lightweight frontend static assets
frontend_dir = settings.frontend_dir
if (frontend_dir / "css").is_dir():
    app.mount("/css", StaticFiles(directory=str(frontend_dir / "css")), name="css")
if (frontend_dir / "js").is_dir():
    app.mount("/js", StaticFiles(directory=str(frontend_dir / "js")), name="js")


@app.get("/")
def serve_index():
    index_path = frontend_dir / "index.html"
    return FileResponse(str(index_path), media_type="text/html")


@app.get("/{full_path:path}")
def spa_fallback(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "API endpoint not found."})
    # Serve explicit asset if inside frontend dir, else SPA index
    candidate = (frontend_dir / full_path).resolve()
    if frontend_dir.resolve() in candidate.parents and candidate.is_file():
        return FileResponse(str(candidate))
    return FileResponse(str(frontend_dir / "index.html"), media_type="text/html")
