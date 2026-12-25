import asyncio
import os
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from app.api.routes import router
from app.db.repo import engine
from app.domain.errors import Failure
from app.privacy.vault import log
from app.services.orchestrator import locks
from app.services.understanding import encoder
from app.services.worker import loop, poll, sweep


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    if len(os.environ["OPS_TOKEN"]) < 20:
        raise RuntimeError("Set a strong OPS_TOKEN")
    await asyncio.to_thread(encoder)
    tasks = [asyncio.create_task(loop(sweep, 30))]
    if os.getenv("TMS_KEY"):
        tasks.append(asyncio.create_task(loop(poll, 300)))
    try:
        yield
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await engine.dispose()
        await locks.dispose()


app = FastAPI(lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1500, compresslevel=3)


@app.middleware("http")
async def safe(
    req: Request, call: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        r = await call(req)
    except Exception:  # noqa: BLE001 - prevent sensitive exception details at the process boundary
        log.error("internal_error")
        r = JSONResponse({"detail": "Unavailable"}, 503)
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
        }
    )
    if req.method == "POST" or r.status_code >= 400:
        log.info("request", status=r.status_code)
    return r


@app.exception_handler(Failure)
async def failure(req: Request, e: Failure) -> Response:
    return JSONResponse({"detail": "Request failed"}, e.status)


@app.exception_handler(RequestValidationError)
async def invalid(req: Request, e: RequestValidationError) -> Response:
    return JSONResponse({"detail": "Invalid input"}, 422)


@app.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "revision": os.getenv("RENDER_GIT_COMMIT", "local")[:12],
        "intent_model": "minilm" if encoder() is not None else "rules",
    }


app.include_router(router)
app.mount("/", StaticFiles(directory="web/dist", html=True, check_dir=False))
