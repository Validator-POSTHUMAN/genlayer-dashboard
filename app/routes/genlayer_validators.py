from __future__ import annotations

import os

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.genlayer_service import GenlayerBridgeError, GenlayerService


router = APIRouter()
templates = Jinja2Templates(directory="templates")

GENLAYER_LIST_TTL = int(os.getenv("GENLAYER_LIST_TTL", "90"))
GENLAYER_DETAIL_TTL = int(os.getenv("GENLAYER_DETAIL_TTL", "180"))

_service = GenlayerService(
    list_ttl=GENLAYER_LIST_TTL,
    detail_ttl=GENLAYER_DETAIL_TTL,
)


@router.get("/api/genlayer/validators/{network_slug}", response_class=JSONResponse)
def api_genlayer_validators(network_slug: str) -> JSONResponse:
    try:
        payload = _service.get_dashboard_payload(network_slug)
        return JSONResponse(payload)
    except GenlayerBridgeError as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


@router.get("/api/genlayer/validators/{network_slug}/{address}", response_class=JSONResponse)
def api_genlayer_validator_detail(network_slug: str, address: str) -> JSONResponse:
    try:
        payload = _service.get_validator_detail(network_slug, address)
        return JSONResponse(payload)
    except GenlayerBridgeError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@router.get("/dashboard/genlayer/validators", response_class=HTMLResponse)
def dashboard_genlayer_validators_root() -> RedirectResponse:
    return RedirectResponse(url="/dashboard/genlayer/validators/asimov")


@router.get("/dashboard/genlayer/validators/{network_slug}", response_class=HTMLResponse)
def dashboard_genlayer_validators(request: Request, network_slug: str):
    info = _service.normalize_network(network_slug)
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
        "network_overview": {},
        "validators": [],
        "governance": {"available": False, "proposals": "—", "votes": "—", "note": "No documented governance methods in genlayer-js."},
        "network": info["slug"],
        "network_label": info["label"],
        "updated_at": None,
        "available_networks": _service.get_network_options(),
    }

    try:
        payload = _service.get_dashboard_payload(info["slug"])
    except Exception as exc:
        error = f"Failed to load GenLayer validator data: {exc}"

    return templates.TemplateResponse(
        request,
        "genlayer_validators.html",
        {
            "page_title": f"GenLayer Validators — {payload['network_label']}",
            "summary": payload["summary"],
            "epoch": payload["epoch"],
            "validators": payload["validators"],
            "network_overview": payload.get("network_overview", {}),
            "network": payload["network"],
            "governance": payload.get("governance", {"available": False, "proposals": "—", "votes": "—", "note": "No documented governance methods in genlayer-js."}),
            "network_label": payload["network_label"],
            "updated_at": payload["updated_at"],
            "available_networks": payload["available_networks"],
            "error": error,
        },
    )
