# ต่อบอต OpenClaw กับ FreeLLMAPI ในเครื่อง โดยเจ้าของพิมพ์คีย์เองและคีย์ไม่ถูกแสดง
"""Point OpenClaw at a FreeLLMAPI service on this PC.

Run with: python scripts/connect_freellmapi.py [--port 31415]
"""
from __future__ import annotations

import argparse
import getpass
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

PROVIDER = "freellmapi"
MODEL = f"{PROVIDER}/auto"
CONFIG = Path.home() / ".openclaw" / "openclaw.json"
WARNING = """ข้อความที่คุยกับบอตและรายการงานจะถูกส่งไปยังผู้ให้บริการ AI ที่เปิดไว้ใน FreeLLMAPI
บางรายใช้ข้อมูลไปพัฒนาบริการ ให้เปิดเฉพาะรายที่คุณรับได้"""


class SetupError(RuntimeError):
    """A step failed; the message is safe to show."""


def check_service(port: int, key: str) -> None:
    """Confirm the key works, without following redirects off this PC."""
    session = requests.Session()
    session.trust_env = False  # A system proxy must not see the key.
    try:
        response = session.get(
            f"http://127.0.0.1:{port}/v1/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=10,
            allow_redirects=False,
        )
    except requests.RequestException:
        raise SetupError(f"ต่อ FreeLLMAPI ที่พอร์ต {port} ไม่ได้ เปิดแอปก่อน หรือใส่ --port ให้ตรง") from None
    if response.status_code in (401, 403):
        raise SetupError("คีย์ไม่ถูกต้อง ใช้ Unified API key จากหน้า Keys")
    if response.status_code != 200:
        raise SetupError(f"FreeLLMAPI ตอบ HTTP {response.status_code}")


def build_patch(config: dict[str, Any], port: int) -> dict[str, Any]:
    """Return only the changes. Arrays replace the old value, so keep its items."""
    defaults = config.get("agents", {}).get("defaults", {})
    allowed = defaults.get("modelPolicy", {}).get("allow")
    denied = config.get("tools", {}).get("deny", [])
    agent: dict[str, Any] = {
        "model": {"primary": MODEL},
        "models": {MODEL: {}},
        # These modes hide tools behind extra requests, which wastes a free quota.
        "experimental": {"localModelLean": False},
    }
    if allowed:
        agent["modelPolicy"] = {"allow": list(dict.fromkeys([*allowed, MODEL]))}
    return {
        "agents": {"defaults": agent},
        "models": {
            "providers": {
                PROVIDER: {
                    "baseUrl": f"http://127.0.0.1:{port}/v1",
                    "api": "openai-completions",
                    "timeoutSeconds": 120,
                    "models": [
                        {
                            "id": "auto",
                            "name": "FreeLLMAPI auto",
                            "reasoning": False,
                            "input": ["text"],
                            "contextWindow": 32000,
                            "contextTokens": 16000,
                            "maxTokens": 1024,
                        }
                    ],
                }
            }
        },
        # The bot does not need to administer its own Gateway.
        "tools": {"toolSearch": False, "deny": list(dict.fromkeys([*denied, "gateway"]))},
    }


def run_openclaw(command: str, *arguments: str, stdin: str = "", timeout: int = 180) -> str:
    # Arguments are constants. Secrets go through stdin, never the command line.
    try:
        completed = subprocess.run(
            [command, *arguments],
            input=stdin,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise SetupError(f"openclaw {arguments[0]} ไม่สำเร็จ") from None
    if completed.returncode:
        raise SetupError(f"openclaw {arguments[0]} {arguments[1]} ไม่สำเร็จ (exit {completed.returncode})")
    return completed.stdout


def connect(command: str, port: int, key: str, config_path: Path) -> str:
    """Change the config, save the key, restart, and return the bot's test answer."""
    check_service(port, key)
    try:
        original = config_path.read_bytes()
        patch = build_patch(json.loads(original), port)
        backup = config_path.with_name(f"openclaw.json.pre-freellmapi-{datetime.now():%Y%m%d-%H%M%S}")
        with backup.open("xb") as file:
            file.write(original)
    except (OSError, ValueError):
        raise SetupError(f"อ่านหรือสำรอง {config_path} ไม่ได้ จึงยังไม่ได้แก้อะไร") from None
    print(f"สำรองค่าเดิมไว้ที่ {backup}")
    # The key goes first: a failure here leaves the current model in use.
    run_openclaw(command, "models", "auth", "paste-api-key", "--provider", PROVIDER, stdin=key + "\n")
    run_openclaw(command, "config", "patch", "--stdin", stdin=json.dumps(patch))
    run_openclaw(command, "config", "validate")
    run_openclaw(command, "gateway", "restart")
    return run_openclaw(
        command,
        "agent", "--agent", "main", "--session-id", "mastercontrol-check",
        "--message", "Use the MasterControl tool to count my open tasks. Answer in one short Thai sentence.",
        timeout=300,
    ).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Connect OpenClaw to FreeLLMAPI on this PC")
    parser.add_argument("--port", type=int, default=31415)
    port = parser.parse_args().port
    command = shutil.which("openclaw")
    if not command:
        print("ไม่พบ openclaw", file=sys.stderr)
        return 1
    print(WARNING)
    key = getpass.getpass("วาง Unified API key แล้วกด Enter (ตัวอักษรจะไม่แสดง กด Enter เปล่าเพื่อยกเลิก): ").strip()
    if not key:
        print("ยกเลิกแล้ว ไม่มีอะไรเปลี่ยน")
        return 0
    try:
        answer = connect(command, port, key, CONFIG)
    except SetupError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"บอตตอบว่า: {answer}\nเทียบจำนวนงานกับหน้า MasterControl ก่อนเชื่อคำตอบ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
