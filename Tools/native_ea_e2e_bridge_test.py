#!/usr/bin/env python3
"""True Native C++17 EA <-> Real Operational Backend HTTP Protocol v1 Integration Test."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Backend"))

from app.platform.database import TickframeDatabase
from app.platform.http_server import create_http_server
from app.platform.service import TickframePlatformService


def run_native_ea_backend_bridge_test() -> dict:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        bin_path = tmp / "native_ea_bridge_driver"
        cpp_src = REPO_ROOT / "EA/Tests/Stage2RecoveryOwner/native_ea_bridge_driver.cpp"
        mqh_src = (REPO_ROOT / "EA/Include/USTS/Integration/UstsBridgeProtocol.mqh").read_text(encoding="ascii")
        portable = mqh_src.replace(r"#include <USTS\Integration\UstsOperationalRuntime.mqh>", "", 1)
        (tmp / "usts_bridge_portable.hpp").write_text(portable, encoding="ascii")
        comp = subprocess.run(
            ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", f"-I{tmp}", str(cpp_src), "-o", str(bin_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if comp.returncode != 0:
            raise RuntimeError(f"Native C++17 compile failed:\n{comp.stderr}")

        db = TickframeDatabase(tmp / "native_e2e.db")
        svc = TickframePlatformService(db)
        svc.create_user("native_owner", "NativeOwnerPass123!", role="OWNER", enable_totp=False)
        server = create_http_server("127.0.0.1", 0, svc, max_requests_per_min=1000)
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()

        proc = subprocess.Popen(
            [str(bin_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert proc.stdin is not None and proc.stdout is not None

        try:
            with httpx.Client(timeout=10.0) as client:
                tok = client.post(
                    f"{base}/api/v1/auth/login",
                    json={"username": "native_owner", "password": "NativeOwnerPass123!"},
                ).json()["token"]
                auth = {"Authorization": f"Bearer {tok}"}

                reg = client.post(
                    f"{base}/api/v1/ea/devices",
                    headers=auth,
                    json={"device_id": "native-cpp-ea-01", "label": "Compiled Native C++17 EA", "environment": "SIMULATED"},
                ).json()
                dev_hdrs = {
                    "X-Tickframe-Protocol": "1",
                    "X-Tickframe-Device-Id": "native-cpp-ea-01",
                    "X-Tickframe-Device-Token": reg["device_token"],
                }

                # 1. Native C++17 EA emits actual Protocol v1 heartbeat JSON -> POST to Backend
                proc.stdin.write("HEARTBEAT\n")
                proc.stdin.flush()
                hb_json = json.loads(proc.stdout.readline())
                assert hb_json["protocol_version"] == 1
                assert hb_json["overall_shutdown"] is False
                hb_resp = client.post(f"{base}/api/v1/bridge/heartbeat", headers=dev_hdrs, json=hb_json)
                assert hb_resp.status_code == 200, hb_resp.text

                # 2. Queue operator commands via Dashboard API
                for kind, arg in [("SET_PAPER_SIM", 0), ("SET_INSTRUMENT", 7), ("SET_DEMO_CONTROLLED", 0), ("EMERGENCY_STOP", 0)]:
                    r = client.post(
                        f"{base}/api/v1/commands",
                        headers=auth,
                        json={"device_id": "native-cpp-ea-01", "kind": kind, "arg_int": arg, "confirmed": True},
                    )
                    assert r.status_code == 201

                # 3. Poll exact wire lines from Backend -> feed into compiled native C++17 EA -> POST native ACK JSON back
                polled = client.post(f"{base}/api/v1/bridge/commands/poll", headers=dev_hdrs, json={}).json()
                wire_lines = [ln for ln in polled["wire"].splitlines() if ln.strip()]
                assert len(wire_lines) == 4
                acked = []
                for wl in wire_lines:
                    proc.stdin.write(f"WIRE {wl}\n")
                    proc.stdin.flush()
                    ack_json = json.loads(proc.stdout.readline())
                    assert ack_json["status"] == "CONFIRMED", ack_json
                    cid = ack_json["command_id"]
                    ack_resp = client.post(f"{base}/api/v1/bridge/commands/{cid}/ack", headers=dev_hdrs, json=ack_json)
                    assert ack_resp.status_code == 200, ack_resp.text
                    acked.append(ack_json)

                # 4. Native replay protection: re-sending last wire line must be REJECTED by C++17 EA
                proc.stdin.write(f"WIRE {wire_lines[-1]}\n")
                proc.stdin.flush()
                replay_ack = json.loads(proc.stdout.readline())
                assert replay_ack["status"] == "REJECTED"

                # 5. Native live-auto refusal: synthetic CMD|999|4|0 must be REJECTED by C++17 EA
                proc.stdin.write("WIRE CMD|999|4|0\n")
                proc.stdin.flush()
                live_ack = json.loads(proc.stdout.readline())
                assert live_ack["status"] == "REJECTED"

                # 6. Send final native heartbeat after commands and verify Dashboard state
                proc.stdin.write("HEARTBEAT\n")
                proc.stdin.flush()
                hb2 = json.loads(proc.stdout.readline())
                assert client.post(f"{base}/api/v1/bridge/heartbeat", headers=dev_hdrs, json=hb2).status_code == 200
                ov = client.get(f"{base}/api/v1/overview", headers=auth).json()
                assert ov["ea"]["connection_status"] == "CONNECTED"
                assert ov["ea"]["selected_instrument"] == 7
                assert ov["ea"]["runtime_mode_name"] == "OFF"  # After EMERGENCY_STOP

                proc.stdin.write("QUIT\n")
                proc.stdin.flush()
                proc.wait(timeout=5)
                assert proc.returncode == 0

                return {
                    "passed": True,
                    "native_commands_confirmed": len(acked),
                    "replay_rejected_by_native_ea": replay_ack["status"] == "REJECTED",
                    "live_auto_rejected_by_native_ea": live_ack["status"] == "REJECTED",
                    "final_selected_instrument": ov["ea"]["selected_instrument"],
                    "final_runtime_mode": ov["ea"]["runtime_mode_name"],
                }
        finally:
            if proc.poll() is None:
                proc.kill()
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    res = run_native_ea_backend_bridge_test()
    print(json.dumps(res, indent=2))
