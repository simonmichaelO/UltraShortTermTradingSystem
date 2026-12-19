"""Zero-dependency HTTP/JSON server for the Tickframe /api/v1/* operational contract."""
from __future__ import annotations

import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.platform.database import TickframeDatabase
from app.platform.security import SlidingWindowRateLimiter
from app.platform.service import ApiError, TickframePlatformService

ACK_RE = re.compile(r"^/api/v1/bridge/commands/(\d+)/ack$")
ALERT_ACK_RE = re.compile(r"^/api/v1/alerts/(\d+)/ack$")
INST_RE = re.compile(r"^/api/v1/instruments/(\d+)$")
STRAT_RE = re.compile(r"^/api/v1/strategies/(\d+)$")
USER_ACTIVE_RE = re.compile(r"^/api/v1/users/(\d+)/active$")
DEV_ROTATE_RE = re.compile(r"^/api/v1/ea/devices/([^/]+)/rotate$")
DEV_REVOKE_RE = re.compile(r"^/api/v1/ea/devices/([^/]+)/revoke$")


def _extract_bearer(headers: Any) -> str | None:
    if not headers:
        return None
    for k, v in headers.items():
        lk = str(k).lower()
        if lk == "authorization" and isinstance(v, str) and v.startswith("Bearer "):
            return v[7:].strip()
        if lk == "x-tickframe-session" and isinstance(v, str) and v.strip():
            return v.strip()
    return None


def dispatch_request(
    service: TickframePlatformService,
    limiter: SlidingWindowRateLimiter,
    method: str,
    path: str,
    headers: dict[str, str],
    body_bytes: bytes,
    client_ip: str = "127.0.0.1",
) -> tuple[int, dict[str, Any]]:
    """Framework-agnostic router shared by stdlib HTTP server and tests."""
    if not limiter.allow(f"{client_ip}:{path}"):
        return 429, {"error": "RATE_LIMITED", "message": "Too many requests."}
    try:
        payload: dict[str, Any] = {}
        if body_bytes:
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ApiError(400, "INVALID_JSON", "JSON object body required.")
            except json.JSONDecodeError as exc:
                raise ApiError(400, "INVALID_JSON", "Malformed JSON body.") from exc

        # Public health check
        if method == "GET" and path == "/api/v1/health":
            return 200, {"status": "ok", "environment": "DEMO_ONLY", "live_trading_locked": True, "protocol_version": 1}

        # Auth endpoints
        if method == "POST" and path == "/api/v1/auth/login":
            return 200, service.login(
                str(payload.get("username", "")),
                str(payload.get("password", "")),
                payload.get("totp_code"),
                client_ip=client_ip,
            )
        if method == "POST" and path == "/api/v1/auth/logout":
            tok = _extract_bearer(headers)
            service.authenticate_session(tok)
            return 200, service.logout(tok or "")
        if method == "GET" and path == "/api/v1/auth/me":
            user = service.authenticate_session(_extract_bearer(headers))
            return 200, {"user": user}
        if method == "POST" and path == "/api/v1/auth/2fa/setup":
            user = service.authenticate_session(_extract_bearer(headers))
            return 200, service.setup_totp(user)
        if method == "POST" and path == "/api/v1/auth/2fa/enable":
            user = service.authenticate_session(_extract_bearer(headers))
            return 200, service.enable_totp(user, str(payload.get("totp_code", "")))
        if method == "POST" and path == "/api/v1/auth/2fa/disable":
            user = service.authenticate_session(_extract_bearer(headers))
            return 200, service.disable_totp(user, str(payload.get("password", "")))
        if method == "POST" and path == "/api/v1/auth/password":
            user = service.authenticate_session(_extract_bearer(headers))
            return 200, service.change_password(
                user, str(payload.get("current_password", "")), str(payload.get("new_password", ""))
            )

        # Bridge Protocol v1 endpoints (Device Token Auth)
        if path.startswith("/api/v1/bridge/"):
            proto = int(headers.get("X-Tickframe-Protocol", headers.get("x-tickframe-protocol", "1")))
            dev = service.authenticate_device(
                headers.get("X-Tickframe-Device-Id") or headers.get("x-tickframe-device-id"),
                headers.get("X-Tickframe-Device-Token") or headers.get("x-tickframe-device-token"),
                protocol_version=proto,
            )
            if method == "POST" and path == "/api/v1/bridge/heartbeat":
                return 200, service.ingest_heartbeat(dev, payload)
            if method == "POST" and path == "/api/v1/bridge/telemetry":
                return 200, service.ingest_telemetry(dev, payload)
            if method == "POST" and path == "/api/v1/bridge/commands/poll":
                return 200, service.poll_commands(dev)
            m_ack = ACK_RE.match(path)
            if method == "POST" and m_ack:
                return 200, service.ack_command(dev, int(m_ack.group(1)), payload)
            raise ApiError(404, "NOT_FOUND", "Unknown bridge endpoint.")

        # Authenticated Dashboard API endpoints
        user = service.authenticate_session(_extract_bearer(headers))
        if method == "GET" and path == "/api/v1/overview":
            return 200, service.get_overview()
        if method == "GET" and path == "/api/v1/trading":
            return 200, service.get_trading_activity()
        if method == "GET" and path == "/api/v1/strategies":
            return 200, service.get_strategies()
        if method == "GET" and path == "/api/v1/risk":
            return 200, service.get_risk()
        if method == "GET" and path == "/api/v1/ea/instances":
            return 200, service.get_ea_instances()
        if method == "POST" and path == "/api/v1/ea/devices":
            if user["role"] != "OWNER":
                raise ApiError(403, "FORBIDDEN", "Only OWNER may register EA devices.")
            return 201, service.register_device(
                str(payload.get("device_id", "")),
                str(payload.get("label", "")),
                str(payload.get("environment", "DEMO")),
                actor_username=user["username"],
            )
        if method == "GET" and path == "/api/v1/alerts":
            return 200, service.get_alerts()
        m_alert = ALERT_ACK_RE.match(path)
        if method == "POST" and m_alert:
            return 200, service.acknowledge_alert(user, int(m_alert.group(1)))
        if method == "GET" and path == "/api/v1/commands":
            return 200, service.get_commands()
        if method == "POST" and path == "/api/v1/commands":
            return 201, service.queue_command(
                user,
                str(payload.get("device_id", "")),
                str(payload.get("kind", "")),
                int(payload.get("arg_int", 0)),
                bool(payload.get("arg_bool", False)),
                bool(payload.get("confirmed", False)),
                payload.get("idempotency_key"),
            )
        if method == "GET" and path == "/api/v1/audit":
            return 200, service.get_audit_logs()
        m_inst = INST_RE.match(path)
        if method == "PUT" and m_inst:
            return 200, service.update_instrument_symbol(
                user,
                int(m_inst.group(1)),
                str(payload.get("broker_symbol", "")),
                bool(payload.get("enabled", True)),
            )
        m_strat = STRAT_RE.match(path)
        if method == "PUT" and m_strat:
            return 200, service.toggle_strategy(user, int(m_strat.group(1)), bool(payload.get("enabled", True)))
        if method == "GET" and path == "/api/v1/users":
            return 200, service.list_users(user)
        if method == "POST" and path == "/api/v1/users":
            if user["role"] != "OWNER":
                raise ApiError(403, "FORBIDDEN", "Only OWNER may create users.")
            return 201, service.create_user(
                str(payload.get("username", "")),
                str(payload.get("password", "")),
                str(payload.get("role", "VIEWER")).upper(),
                bool(payload.get("enable_totp", False)),
            )
        m_uact = USER_ACTIVE_RE.match(path)
        if method == "PUT" and m_uact:
            return 200, service.set_user_active(user, int(m_uact.group(1)), bool(payload.get("active", True)))
        m_rot = DEV_ROTATE_RE.match(path)
        if method == "POST" and m_rot:
            return 200, service.rotate_device_token(user, m_rot.group(1))
        m_rev = DEV_REVOKE_RE.match(path)
        if method == "POST" and m_rev:
            return 200, service.revoke_device(user, m_rev.group(1))
        if method == "GET" and path == "/api/v1/metrics":
            return 200, service.get_metrics()
        if method == "GET" and path == "/api/v1/export/trades.csv":
            return 200, {"filename": "tickframe-trades.csv", "content_type": "text/csv", "csv": service.export_trades_csv()}
        if method == "GET" and path == "/api/v1/export/audit.csv":
            return 200, {"filename": "tickframe-audit.csv", "content_type": "text/csv", "csv": service.export_audit_csv()}
        raise ApiError(404, "NOT_FOUND", f"No route for {method} {path}")
    except ApiError as err:
        return err.status_code, {"error": err.code, "message": err.message}


def create_http_server(
    host: str,
    port: int,
    service: TickframePlatformService,
    static_dir: Path | None = None,
    max_requests_per_min: int = 600,
) -> ThreadingHTTPServer:
    limiter = SlidingWindowRateLimiter(max_requests=max_requests_per_min, window_seconds=60)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-Tickframe-Session, X-Tickframe-Device-Id, X-Tickframe-Device-Token, X-Tickframe-Protocol, X-Tickframe-Message-Id")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-Tickframe-Session, X-Tickframe-Device-Id, X-Tickframe-Device-Token, X-Tickframe-Protocol, X-Tickframe-Message-Id")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
            self.end_headers()

        def _handle(self, method: str) -> None:
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/"):
                clen = int(self.headers.get("Content-Length", "0") or "0")
                body = self.rfile.read(clen) if clen > 0 else b""
                hdrs = {k: v for k, v in self.headers.items()}
                code, resp = dispatch_request(
                    service, limiter, method, parsed.path, hdrs, body, client_ip=self.client_address[0]
                )
                self._send_json(code, resp)
                return
            if method == "GET" and static_dir is not None and static_dir.is_dir():
                rel = parsed.path.lstrip("/") or "index.html"
                candidate = (static_dir / rel).resolve()
                if not str(candidate).startswith(str(static_dir.resolve())) or not candidate.is_file():
                    candidate = static_dir / "index.html"
                if candidate.is_file():
                    ctype, _ = mimetypes.guess_type(str(candidate))
                    raw = candidate.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", ctype or "application/octet-stream")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
            self._send_json(404, {"error": "NOT_FOUND", "message": "Resource not found."})

        def do_GET(self) -> None:
            self._handle("GET")

        def do_POST(self) -> None:
            self._handle("POST")

        def do_PUT(self) -> None:
            self._handle("PUT")

    return ThreadingHTTPServer((host, port), Handler)
