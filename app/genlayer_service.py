from __future__ import annotations

import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Any

import yaml


ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
TABLE_ROW_RE = re.compile(
    r"^\s*│\s*(\d+)\s*│\s*(.*?)\s*│\s*(.*?)\s*│\s*(.*?)\s*│\s*(.*?)\s*│\s*(.*?)\s*│\s*(.*?)\s*│\s*(.*?)\s*│\s*$"
)
HEX_RE = re.compile(r"0x[a-fA-F0-9]{40}$")


@dataclass
class CacheEntry:
    value: Any
    expires_at: float


class GenlayerCLIError(RuntimeError):
    pass


class GenlayerService:
    ALLOWED_CLI_BIN = "/usr/bin/genlayer"
    ALLOWED_NETWORKS = {"testnet-asimov"}
    MAX_DETAIL_CACHE = 256
    COMMAND_TIMEOUT_SECONDS = 15

    def __init__(
        self,
        network: str = "testnet-asimov",
        list_ttl: int = 90,
        detail_ttl: int = 180,
    ) -> None:
        self.cli_bin = self.ALLOWED_CLI_BIN
        self.network = network if network in self.ALLOWED_NETWORKS else "testnet-asimov"
        self.list_ttl = list_ttl
        self.detail_ttl = detail_ttl

        self._list_cache: CacheEntry | None = None
        self._detail_cache: dict[str, CacheEntry] = {}
        self._lock = threading.Lock()

    def get_dashboard_payload(self, force: bool = False) -> dict[str, Any]:
        now = time.time()

        with self._lock:
            if not force and self._list_cache and self._list_cache.expires_at > now:
                return self._list_cache.value

        self._ensure_cli_exists()

        validators_output = self._run_validators_all()
        epoch_output = self._run_epoch_info()

        validators = self._parse_validators_table(validators_output)
        summary = self._build_summary(validators)
        epoch = self._parse_epoch_info(epoch_output)

        payload = {
            "summary": summary,
            "epoch": epoch,
            "validators": validators,
            "network": self.network,
            "updated_at": self._now_iso(),
        }

        with self._lock:
            self._list_cache = CacheEntry(value=payload, expires_at=now + self.list_ttl)

        return payload

    def get_validator_detail(self, address: str, force: bool = False) -> dict[str, Any]:
        if not self._is_hex_address(address):
            raise GenlayerCLIError("Invalid validator address")

        now = time.time()

        with self._lock:
            cached = self._detail_cache.get(address)
            if not force and cached and cached.expires_at > now:
                return cached.value

        self._ensure_cli_exists()

        output = self._run_validator_info(address)
        detail = self._parse_validator_detail(output)
        detail["address"] = address
        detail["updated_at"] = self._now_iso()

        with self._lock:
            if len(self._detail_cache) >= self.MAX_DETAIL_CACHE:
                self._detail_cache.clear()

            self._detail_cache[address] = CacheEntry(
                value=detail,
                expires_at=now + self.detail_ttl,
            )

        return detail

    def _ensure_cli_exists(self) -> None:
        if self.cli_bin != self.ALLOWED_CLI_BIN:
            raise GenlayerCLIError("CLI path not allowed")

        if shutil.which(self.cli_bin):
            return

        raise GenlayerCLIError("GenLayer CLI not found")

    def _run_validators_all(self) -> str:
        return self._run_fixed(["staking", "validators", "--all"])

    def _run_epoch_info(self) -> str:
        return self._run_fixed(["staking", "epoch-info"])

    def _run_validator_info(self, address: str) -> str:
        if not self._is_hex_address(address):
            raise GenlayerCLIError("Invalid validator address")
        return self._run_fixed(["staking", "validator-info", address, "--debug"])

    def _run_fixed(self, args: list[str]) -> str:
        allowed_static = {
            ("staking", "validators", "--all"),
            ("staking", "epoch-info"),
        }

        is_allowed = tuple(args) in allowed_static

        if not is_allowed:
            is_allowed = (
                len(args) == 4
                and args[0] == "staking"
                and args[1] == "validator-info"
                and self._is_hex_address(args[2])
                and args[3] == "--debug"
            )

        if not is_allowed:
            raise GenlayerCLIError("Command not allowed")

        if self.network not in self.ALLOWED_NETWORKS:
            raise GenlayerCLIError("Network not allowed")

        cmd = [self.ALLOWED_CLI_BIN] + args + ["--network", self.network]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                timeout=self.COMMAND_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise GenlayerCLIError("GenLayer CLI timeout") from exc

        stdout = self._clean(proc.stdout or "")
        stderr = self._clean(proc.stderr or "")

        if proc.returncode != 0:
            short_stderr = stderr[:500] + ("..." if len(stderr) > 500 else "")
            raise GenlayerCLIError(f"Command failed: {short_stderr or 'unknown error'}")

        return stdout

    def _clean(self, text: str) -> str:
        return ANSI_RE.sub("", text).replace("\r", "").strip()

    def _parse_validators_table(self, text: str) -> list[dict[str, Any]]:
        lines = text.splitlines()
        rows: list[dict[str, Any]] = []

        i = 0
        while i < len(lines):
            line = lines[i]
            match = TABLE_ROW_RE.match(line)
            if not match:
                i += 1
                continue

            row_num, col_validator, col_self, col_deleg, col_pending, col_primed, col_weight, col_status = match.groups()

            if not row_num.isdigit():
                i += 1
                continue

            validator_name = col_validator.strip()
            address = ""

            if i + 1 < len(lines):
                next_line = lines[i + 1]
                hex_match = re.search(r"0x[a-fA-F0-9]{40}", next_line)
                if hex_match:
                    address = hex_match.group(0)

            if not address and self._is_hex_address(validator_name):
                address = validator_name

            if not address:
                i += 1
                continue

            status_raw = col_status.strip()

            rows.append(
                {
                    "index": int(row_num),
                    "address": address,
                    "validator": validator_name,
                    "self_stake": self._none_if_dash(col_self),
                    "delegated": self._none_if_dash(col_deleg),
                    "pending": self._none_if_dash(col_pending),
                    "primed": self._none_if_dash(col_primed),
                    "weight": self._none_if_dash(col_weight),
                    "status": self._normalize_status(status_raw),
                    "status_raw": self._beautify_status(status_raw),
                    "is_address_name": self._is_hex_address(validator_name),
                }
            )
            i += 1

        return rows

    def _build_summary(self, validators: list[dict[str, Any]]) -> dict[str, Any]:
        counts = {
            "total": len(validators),
            "active": 0,
            "quarantined": 0,
            "banned": 0,
            "pending": 0,
            "unknown": 0,
        }

        for row in validators:
            status = row.get("status", "unknown")
            counts[status] = counts.get(status, 0) + 1

        return counts

    def _parse_epoch_info(self, text: str) -> dict[str, Any]:
        out: dict[str, Any] = {
            "current_epoch": None,
            "current_epoch_since": None,
            "next_epoch_in": None,
            "validators": None,
            "weight": None,
            "slashed": None,
            "previous_epoch": None,
            "inflation": None,
            "claimed": None,
            "unclaimed": None,
            "previous_slashed": None,
            "min_epoch_duration": None,
            "validator_min_stake": None,
            "delegator_min_stake": None,
        }

        for line in text.splitlines():
            s = line.strip()
            if not s:
                continue

            if s.startswith("Current Epoch:"):
                rest = s.split(":", 1)[1].strip()
                match = re.match(r"(\d+)\s+\((.*?)\)$", rest)
                if match:
                    out["current_epoch"] = match.group(1)
                    out["current_epoch_since"] = match.group(2)
                else:
                    out["current_epoch"] = rest
            elif s.startswith("Next Epoch:"):
                out["next_epoch_in"] = s.split(":", 1)[1].strip()
            elif s.startswith("Validators:"):
                out["validators"] = s.split(":", 1)[1].strip()
            elif s.startswith("Weight:"):
                out["weight"] = s.split(":", 1)[1].strip()
            elif s.startswith("Slashed:") and out["slashed"] is None:
                out["slashed"] = s.split(":", 1)[1].strip()
            elif s.startswith("Previous Epoch:"):
                out["previous_epoch"] = s.split(":", 1)[1].strip()
            elif s.startswith("Inflation:"):
                out["inflation"] = s.split(":", 1)[1].strip()
            elif s.startswith("Claimed:"):
                out["claimed"] = s.split(":", 1)[1].strip()
            elif s.startswith("Unclaimed:"):
                out["unclaimed"] = s.split(":", 1)[1].strip()
            elif s.startswith("Slashed:") and out["slashed"] is not None:
                out["previous_slashed"] = s.split(":", 1)[1].strip()
            elif s.startswith("Min Epoch Duration:"):
                out["min_epoch_duration"] = s.split(":", 1)[1].strip()
            elif s.startswith("Validator Min Stake:"):
                out["validator_min_stake"] = s.split(":", 1)[1].strip()
            elif s.startswith("Delegator Min Stake:"):
                out["delegator_min_stake"] = s.split(":", 1)[1].strip()

        return out

    def _parse_validator_detail(self, text: str) -> dict[str, Any]:
        parsed = self._parse_js_object_via_yaml(text)
        if not parsed:
            return {"raw": {"raw_text": "Unable to parse validator detail"}}

        identity = parsed.get("identity") or {}
        withdrawals = parsed.get("selfStakePendingWithdrawals")
        if withdrawals == "None":
            withdrawals = None

        safe_raw = self._redact_detail(parsed)

        return {
            "current_epoch": parsed.get("currentEpoch"),
            "validator": parsed.get("validator"),
            "owner": parsed.get("owner"),
            "operator": parsed.get("operator"),
            "v_stake": parsed.get("vStake"),
            "v_shares": parsed.get("vShares"),
            "d_stake": parsed.get("dStake"),
            "d_shares": parsed.get("dShares"),
            "v_deposit": parsed.get("vDeposit"),
            "v_withdrawal": parsed.get("vWithdrawal"),
            "e_primed": parsed.get("ePrimed"),
            "needs_priming": parsed.get("needsPriming"),
            "live": parsed.get("live"),
            "banned": parsed.get("banned"),
            "self_stake_pending_deposits": parsed.get("selfStakePendingDeposits"),
            "self_stake_pending_withdrawals": withdrawals,
            "moniker": identity.get("moniker"),
            "website": identity.get("website"),
            "description": identity.get("description"),
            "twitter": identity.get("twitter"),
            "github": identity.get("github"),
            "email": identity.get("email"),
            "logo_uri": identity.get("logoUri"),
            "raw": safe_raw,
        }

    def _parse_js_object_via_yaml(self, text: str) -> dict[str, Any] | None:
        text = self._clean(text)
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None

        obj_text = text[start:end + 1]

        try:
            parsed = yaml.safe_load(obj_text)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return None

        return None

    def _redact_detail(self, parsed: dict[str, Any]) -> dict[str, Any]:
        out = dict(parsed)
        return out

    def _normalize_status(self, value: str) -> str:
        low = value.lower().strip()
        if low.startswith("active"):
            return "active"
        if low.startswith("quarant"):
            return "quarantined"
        if low.startswith("banned"):
            return "banned"
        if low.startswith("pending"):
            return "pending"
        return "unknown"

    def _beautify_status(self, value: str) -> str:
        low = value.lower().strip()
        if low.startswith("quarant("):
            return value.replace("quarant", "quarantined")
        return value

    def _none_if_dash(self, value: str) -> str | None:
        v = value.strip()
        return None if v in {"", "-"} else v

    def _is_hex_address(self, value: str) -> bool:
        if not isinstance(value, str):
            return False
        value = value.strip()
        return bool(HEX_RE.fullmatch(value))

    def _now_iso(self) -> str:
        return time.strftime("%Y-%m-%d %H:%M:%S")