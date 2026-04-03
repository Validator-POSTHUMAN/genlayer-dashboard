from __future__ import annotations

import os

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from app.genlayer_service import GenlayerCLIError, GenlayerService


router = APIRouter()
templates = Jinja2Templates(directory="templates")

GENLAYER_NETWORK = os.getenv("GENLAYER_NETWORK", "testnet-asimov")
if GENLAYER_NETWORK != "testnet-asimov":
    GENLAYER_NETWORK = "testnet-asimov"

GENLAYER_LIST_TTL = int(os.getenv("GENLAYER_LIST_TTL", "90"))
GENLAYER_DETAIL_TTL = int(os.getenv("GENLAYER_DETAIL_TTL", "180"))

_service = GenlayerService(
    network=GENLAYER_NETWORK,
    list_ttl=GENLAYER_LIST_TTL,
    detail_ttl=GENLAYER_DETAIL_TTL,
)


@router.get("/api/genlayer/validators", response_class=JSONResponse)
def api_genlayer_validators() -> JSONResponse:
    try:
        payload = _service.get_dashboard_payload()
        return JSONResponse(payload)
    except GenlayerCLIError:
        return JSONResponse({"error": "Failed to load validators"}, status_code=500)


@router.get("/api/genlayer/validators/{address}", response_class=JSONResponse)
def api_genlayer_validator_detail(address: str) -> JSONResponse:
    try:
        payload = _service.get_validator_detail(address)
        return JSONResponse(payload)
    except GenlayerCLIError:
        return JSONResponse({"error": "Invalid validator request"}, status_code=400)


@router.get("/dashboard/genlayer/validators", response_class=HTMLResponse)
def dashboard_genlayer_validators(request: Request):
    error = None
    payload = {
        "summary": {
            "total": 0,
            "active": 0,
            "quarantined": 0,
            "banned": 0,
            "pending": 0,
            "unknown": 0,
        },
        "epoch": {},
        "validators": [],
        "network": GENLAYER_NETWORK,
        "updated_at": None,
    }

    try:
        payload = _service.get_dashboard_payload()
    except Exception:
        error = "Failed to load GenLayer validator data"

    return templates.TemplateResponse(
        "genlayer_validators.html",
        {
            "request": request,
            "page_title": "GenLayer Validators",
            "summary": payload["summary"],
            "epoch": payload["epoch"],
            "validators": payload["validators"],
            "network": payload["network"],
            "updated_at": payload["updated_at"],
            "error": error,
        },
    )