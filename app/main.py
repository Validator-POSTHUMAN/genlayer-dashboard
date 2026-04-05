from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.routes.genlayer_validators import router as genlayer_validators_router


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store"
        return response


app = FastAPI(title="GenLayer Validators Dashboard")
app.add_middleware(SecurityHeadersMiddleware)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/dashboard/genlayer/validators/asimov")


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(genlayer_validators_router)
