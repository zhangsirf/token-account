#!/usr/local/lib/hermes-agent/venv/bin/python
"""Reliable Hermes bridge client for account and payment operations."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


DEFAULT_BASE_URL = "http://104.248.211.46:18080"
HERMES_HOME = Path(os.environ.get("HERMES_HOME", "/root/.hermes"))
SKILL_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = SKILL_DIR / "config.yaml"
STATE_DIR = SKILL_DIR / "state"
STATE_FILE = STATE_DIR / "orders.json"
LOCK_FILE = STATE_DIR / "orders.lock"
IMAGE_DIR = HERMES_HOME / "image_cache"
PROVIDER_ALIASES = {
    "weixin": "wechat",
    "wecom": "wechat",
    "wecom_callback": "wechat",
}
BINDING_CODE_RE = re.compile(r"^HMS-[A-Z0-9]{8}$")


class BridgeError(RuntimeError):
    def __init__(self, message: str, *, status: int = 0, payload: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.payload = payload


def load_skill_config() -> dict[str, str]:
    if not CONFIG_FILE.is_file():
        return {}
    config: dict[str, str] = {}
    for raw_line in CONFIG_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        config[key.strip()] = value
    return config


def integration_base_url() -> str:
    config = load_skill_config()
    base_url = os.environ.get("ACCOUNT_BINDING_BASE_URL", "").strip()
    base_url = base_url or config.get("base_url", "").strip() or DEFAULT_BASE_URL
    base_url = base_url.rstrip("/")
    suffix = "/api/v1/integrations/hermes"
    return base_url if base_url.endswith(suffix) else base_url + suffix


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ[key] = value


def identity() -> tuple[str, str]:
    provider = os.environ.get("HERMES_SESSION_PLATFORM", "").strip().lower()
    provider = PROVIDER_ALIASES.get(provider, provider)
    user_id = os.environ.get("HERMES_SESSION_USER_ID", "").strip()
    if not provider or not user_id:
        raise BridgeError("missing authenticated Hermes session identity")
    return provider, user_id


def token() -> str:
    env_name = load_skill_config().get("service_token_env", "HERMES_INTEGRATION_TOKEN")
    value = os.environ.get(env_name, "").strip()
    if value:
        return value
    load_dotenv(HERMES_HOME / ".env")
    value = os.environ.get(env_name, "").strip()
    if not value:
        raise BridgeError(f"{env_name} is not configured")
    return value


def api_request(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    provider, user_id = identity()
    headers = {
        "Authorization": f"Bearer {token()}",
        "X-Hermes-Provider": provider,
        "X-Hermes-User-ID": user_id,
        "Accept": "application/json",
    }
    encoded = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        encoded = json.dumps(body, separators=(",", ":")).encode("utf-8")
    base_url = integration_base_url()
    request = urllib.request.Request(base_url + path, data=encoded, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"error": {"message": raw or str(exc)}}
        message = payload.get("error", {}).get("message", str(exc))
        raise BridgeError(message, status=exc.code, payload=payload) from exc
    except (OSError, urllib.error.URLError) as exc:
        raise BridgeError(str(exc)) from exc
    data = payload.get("data")
    if not isinstance(data, dict):
        raise BridgeError("account service returned an invalid response", payload=payload)
    return data


def normalize_amount(raw: str) -> tuple[Decimal, str]:
    try:
        amount = Decimal(raw).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise BridgeError("invalid recharge amount") from exc
    if amount <= 0:
        raise BridgeError("recharge amount must be greater than zero")
    return amount, format(amount, "f")


def order_key(provider: str, user_id: str, payment_type: str, order_type: str, amount: str) -> str:
    return "|".join((provider, user_id, payment_type, order_type, amount))


def with_state(callback):
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    with LOCK_FILE.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.is_file() else {}
        except (json.JSONDecodeError, OSError):
            state = {}
        result, changed = callback(state)
        if changed:
            fd, tmp_name = tempfile.mkstemp(prefix="orders.", suffix=".json", dir=STATE_DIR)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as tmp:
                    json.dump(state, tmp, ensure_ascii=True, separators=(",", ":"))
                    tmp.flush()
                    os.fsync(tmp.fileno())
                os.chmod(tmp_name, 0o600)
                os.replace(tmp_name, STATE_FILE)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
        return result


def is_pending(order: dict[str, Any]) -> bool:
    if str(order.get("status", "")).upper() != "PENDING":
        return False
    expires_at = str(order.get("expires_at", "")).strip()
    if not expires_at:
        return True
    try:
        expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    except ValueError:
        return True
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    return expiry > datetime.now(timezone.utc)


def render_qr(order: dict[str, Any]) -> str:
    payload = str(order.get("qr_code") or order.get("pay_url") or "").strip()
    if not payload:
        return ""
    try:
        import qrcode
    except ImportError as exc:
        raise BridgeError("Python qrcode package is not installed") from exc
    provider, user_id = identity()
    safe_provider = "".join(ch for ch in provider if ch.isalnum() or ch in "-_") or "unknown"
    safe_user = "".join(ch for ch in user_id if ch.isalnum() or ch in "-_") or "unknown"
    order_id = str(order.get("order_id", "unknown"))
    IMAGE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = IMAGE_DIR / f"account-{safe_provider}-{safe_user}-order-{order_id}.png"
    image = qrcode.make(payload)
    image.save(path)
    os.chmod(path, 0o600)
    return str(path)


def decorate_order(order: dict[str, Any], *, reused: bool) -> dict[str, Any]:
    result = dict(order)
    if not result.get("order_id") and result.get("id"):
        result["order_id"] = result["id"]
    result["reused"] = reused
    result["media_path"] = render_qr(result)
    return result


def read_cached_pending(key: str) -> dict[str, Any] | None:
    def callback(state: dict[str, Any]):
        cached = state.get(key)
        return (dict(cached) if isinstance(cached, dict) else None), False

    cached = with_state(callback)
    if not cached or not cached.get("order_id"):
        return None
    try:
        current = api_request("GET", f"/me/payment/orders/{cached['order_id']}")
    except BridgeError:
        return None
    if is_pending(current):
        return current

    def remove_callback(state: dict[str, Any]):
        changed = key in state
        state.pop(key, None)
        return None, changed

    with_state(remove_callback)
    return None


def save_order(key: str, order: dict[str, Any]) -> None:
    def callback(state: dict[str, Any]):
        state[key] = order
        return None, True

    with_state(callback)


def recharge(args: argparse.Namespace) -> dict[str, Any]:
    amount, amount_text = normalize_amount(args.amount)
    provider, user_id = identity()
    key = order_key(provider, user_id, args.payment_type, "balance", amount_text)
    cached = read_cached_pending(key)
    if cached:
        return decorate_order(cached, reused=True)
    order = api_request(
        "POST",
        "/me/payment/orders",
        {
            "amount": float(amount),
            "payment_type": args.payment_type,
            "order_type": "balance",
        },
    )
    save_order(key, order)
    return decorate_order(order, reused=False)


def claim_binding(args: argparse.Namespace) -> dict[str, Any]:
    code = args.code.strip().upper()
    if not BINDING_CODE_RE.fullmatch(code):
        raise BridgeError("invalid Hermes binding code")
    provider, user_id = identity()
    binding = api_request(
        "POST",
        "/bindings/claim",
        {
            "code": code,
            "provider": provider,
            "provider_user_id": user_id,
        },
    )
    uuid = binding.get("uuid")
    if not uuid:
        raise BridgeError("account binding response is missing UUID")
    return {"provider": provider, "uuid": uuid}


def read_balance(args: argparse.Namespace) -> dict[str, Any]:
    account = api_request("GET", "/me")
    balance = account.get("balance")
    status = account.get("status")
    if balance is None or status is None:
        raise BridgeError("account response is missing balance or status")
    return {"balance": balance, "status": status}


def read_order(args: argparse.Namespace) -> dict[str, Any]:
    order = api_request("GET", f"/me/payment/orders/{args.order_id}")
    return decorate_order(order, reused=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)

    bind_parser = subparsers.add_parser("bind")
    bind_parser.add_argument("code")
    bind_parser.set_defaults(handler=claim_binding)

    recharge_parser = subparsers.add_parser("recharge")
    recharge_parser.add_argument("amount")
    recharge_parser.add_argument("--payment-type", default="alipay")
    recharge_parser.set_defaults(handler=recharge)

    balance_parser = subparsers.add_parser("balance")
    balance_parser.set_defaults(handler=read_balance)

    order_parser = subparsers.add_parser("order")
    order_parser.add_argument("order_id", type=int)
    order_parser.set_defaults(handler=read_order)

    args = parser.parse_args()
    try:
        result = args.handler(args)
        if args.command == "balance":
            print(f"余额：**{result['balance']}**\n\n账户状态：**{result['status']}**")
            return 0
        if args.command == "bind":
            print(f"绑定成功\n\n平台：**{result['provider']}**")
            return 0
        print(json.dumps({"ok": True, "data": result}, ensure_ascii=False))
        return 0
    except BridgeError as exc:
        if args.command == "bind":
            print(f"绑定失败\n\n原因：**{exc}**")
            return 1
        print(
            json.dumps(
                {
                    "ok": False,
                    "status": exc.status,
                    "error": str(exc),
                    "payload": exc.payload,
                },
                ensure_ascii=False,
            )
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
