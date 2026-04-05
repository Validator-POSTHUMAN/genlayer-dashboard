from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


HEX_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")


@dataclass
class CacheEntry:
    value: Any
    expires_at: float


class GenlayerBridgeError(RuntimeError):
    pass


class GenlayerService:
    ALLOWED_NETWORKS = {
        "asimov": {
            "slug": "asimov",
            "label": "Testnet Asimov",
            "chain_key": "asimov",
        },
        "bradbury": {
            "slug": "bradbury",
            "label": "Testnet Bradbury",
            "chain_key": "bradbury",
        },
    }
    MAX_DETAIL_CACHE = 512
    COMMAND_TIMEOUT_SECONDS = 45

    def __init__(
        self,
        list_ttl: int = 90,
        detail_ttl: int = 180,
        node_bin: str | None = None,
        bridge_script: str | None = None,
    ) -> None:
        self.list_ttl = list_ttl
        self.detail_ttl = detail_ttl
        self.node_bin = node_bin or os.getenv("NODE_BIN", "node")
        default_bridge = Path(__file__).resolve().parent / "node_bridge" / "genlayer_bridge.mjs"
        self.bridge_script = Path(bridge_script or os.getenv("GENLAYER_BRIDGE_SCRIPT", default_bridge)).resolve()
        self.project_root = self.bridge_script.parent.parent.resolve()

        self._list_cache: dict[str, CacheEntry] = {}
        self._detail_cache: dict[tuple[str, str], CacheEntry] = {}
        self._lock = threading.Lock()

    def normalize_network(self, network: str | None) -> dict[str, str]:
        if not network:
            return self.ALLOWED_NETWORKS["asimov"]
        return self.ALLOWED_NETWORKS.get(str(network).strip().lower(), self.ALLOWED_NETWORKS["asimov"])

    def get_dashboard_payload(self, network: str, force: bool = False) -> dict[str, Any]:
        info = self.normalize_network(network)
        slug = info["slug"]
        now = time.time()

        with self._lock:
            cached = self._list_cache.get(slug)
            if not force and cached and cached.expires_at > now:
                return cached.value

        payload = self._run_bridge(["dashboard", info["chain_key"]])
        if not isinstance(payload, dict):
            raise GenlayerBridgeError("Invalid dashboard payload")

        payload.setdefault("summary", {})
        payload.setdefault("epoch", {})
        payload.setdefault("validators", [])
        payload["network"] = slug
        payload["network_label"] = info["label"]
        payload["available_networks"] = self.get_network_options()

        with self._lock:
            self._list_cache[slug] = CacheEntry(value=payload, expires_at=now + self.list_ttl)

        return payload

    def get_validator_detail(self, network: str, address: str, force: bool = False) -> dict[str, Any]:
        if not self._is_hex_address(address):
            raise GenlayerBridgeError("Invalid validator address")

        info = self.normalize_network(network)
        slug = info["slug"]
        cache_key = (slug, address.lower())
        now = time.time()

        with self._lock:
            cached = self._detail_cache.get(cache_key)
            if not force and cached and cached.expires_at > now:
                return cached.value

        detail = self._run_bridge(["validator-detail", info["chain_key"], address])
        if not isinstance(detail, dict):
            raise GenlayerBridgeError("Invalid validator payload")

        dashboard = self.get_dashboard_payload(slug, force=force)
        rows = dashboard.get("validators") if isinstance(dashboard, dict) else []
        row = None
        if isinstance(rows, list):
            lowered = address.lower()
            row = next((item for item in rows if isinstance(item, dict) and str(item.get("address", "")).lower() == lowered), None)

        if isinstance(row, dict):
            detail.setdefault("moniker", row.get("moniker") or row.get("validator") or address)
            detail["status"] = row.get("status", detail.get("status", "unknown"))
            detail["status_raw"] = row.get("status_raw", detail.get("status_raw", "Unknown"))
            detail["total_stake"] = row.get("total_stake", detail.get("total_stake", "—"))
            detail["total_stake_value"] = row.get("total_stake_value", detail.get("total_stake_value"))
            detail["self_stake"] = row.get("self_stake", detail.get("self_stake", detail.get("v_stake", "—")))
            detail["voting_power"] = row.get("voting_power", detail.get("voting_power", "—"))
            detail["voting_power_value"] = row.get("voting_power_value", detail.get("voting_power_value"))
            detail["token_symbol"] = row.get("token_symbol", detail.get("token_symbol", "GEN"))
            detail["list_row"] = row

        detail["network"] = slug
        detail["network_label"] = info["label"]

        with self._lock:
            if len(self._detail_cache) >= self.MAX_DETAIL_CACHE:
                self._detail_cache.clear()
            self._detail_cache[cache_key] = CacheEntry(value=detail, expires_at=now + self.detail_ttl)

        return detail

    def get_network_options(self) -> list[dict[str, str]]:
        return [
            {
                "slug": item["slug"],
                "label": item["label"],
                "dashboard_url": f"/dashboard/genlayer/validators/{item['slug']}",
                "api_url": f"/api/genlayer/validators/{item['slug']}",
            }
            for item in self.ALLOWED_NETWORKS.values()
        ]

    def _run_bridge(self, args: list[str]) -> Any:
        if not self.bridge_script.exists():
            raise GenlayerBridgeError(f"Bridge script not found: {self.bridge_script}")

        cmd = [self.node_bin, str(self.bridge_script), *args]

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                check=False,
                timeout=self.COMMAND_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise GenlayerBridgeError("genlayer-js bridge timeout") from exc
        except FileNotFoundError as exc:
            raise GenlayerBridgeError(f"Node executable not found: {self.node_bin}") from exc

        stdout = (proc.stdout or "").strip()
        stderr = (proc.stderr or "").strip()

        if proc.returncode != 0:
            message = stderr or stdout or "Unknown genlayer-js bridge error"
            raise GenlayerBridgeError(message[:1000])

        if not stdout:
            raise GenlayerBridgeError("Empty bridge response")

        try:
            return json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise GenlayerBridgeError("Invalid JSON from genlayer-js bridge") from exc

    @staticmethod
    def _is_hex_address(address: str) -> bool:
        return bool(HEX_RE.match(address or ""))
