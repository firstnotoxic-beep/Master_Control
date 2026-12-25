# ดึงงานจาก Google Classroom แบบอ่านอย่างเดียว เก็บเป็นงานในเครื่อง
"""Read-only Google Classroom sync.

Run with: python -m core.classroom connect | sync | disconnect
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import secrets
import sqlite3
import sys
import time
import webbrowser
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, tzinfo
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import requests
from dotenv import dotenv_values, set_key, unset_key

from core.db import DEFAULT_DB_PATH, execute, fetch_one, get_connection, init_db

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API_URL = "https://classroom.googleapis.com/v1"
SCOPES = (
    "https://www.googleapis.com/auth/classroom.courses.readonly",
    "https://www.googleapis.com/auth/classroom.coursework.me.readonly",
)
FINISHED_STATES = {"TURNED_IN", "RETURNED"}
SYNC_MINUTES = 30
STALE_HOURS = 3
OLD_WORK_DAYS = 30
LOGIN_SECONDS = 300
REQUEST_TIMEOUT = 20
MAX_PAGES = 50
RECONNECT = "Google ไม่รับสิทธิ์เดิมแล้ว ให้รัน python -m core.classroom connect ใหม่"


class ClassroomError(RuntimeError):
    """A problem whose text is safe to show and log."""


def _credentials() -> dict[str, str]:
    # Read each time: the owner may connect while the scheduler is already running.
    values = dotenv_values(ENV_PATH)
    return {
        name: (values.get(f"GOOGLE_{name.upper()}") or "").strip()
        for name in ("client_id", "client_secret", "refresh_token")
    }


def is_connected() -> bool:
    return all(_credentials().values())


def _post_token(data: dict[str, str]) -> dict[str, Any]:
    try:
        response = requests.post(TOKEN_URL, data=data, timeout=REQUEST_TIMEOUT)
        payload = response.json()
    except (requests.RequestException, ValueError):
        # Do not chain: request errors can carry private values.
        raise ClassroomError("ติดต่อ Google ไม่ได้") from None
    if response.ok and isinstance(payload, dict) and payload.get("access_token"):
        return payload
    code = payload.get("error") if isinstance(payload, dict) else None
    if code == "invalid_grant":
        raise ClassroomError(RECONNECT)
    if code == "admin_policy_enforced":
        raise ClassroomError("โรงเรียนไม่อนุญาตให้แอปนี้อ่าน Classroom")
    if code == "invalid_client":
        raise ClassroomError("GOOGLE_CLIENT_ID หรือ GOOGLE_CLIENT_SECRET ใน .env ไม่ถูกต้อง")
    raise ClassroomError(f"Google ปฏิเสธการเข้าสู่ระบบ (HTTP {response.status_code})")


def _get_all(path: str, key: str, token: str, **params: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for _ in range(MAX_PAGES):
        try:
            response = requests.get(
                f"{API_URL}/{path}",
                params={**params, "pageSize": 100},
                headers={"Authorization": f"Bearer {token}"},
                timeout=REQUEST_TIMEOUT,
            )
            if response.status_code in {401, 403}:
                raise ClassroomError("Google ไม่ให้อ่าน Classroom ตรวจสิทธิ์กับโรงเรียนหรือเชื่อมต่อใหม่")
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            raise ClassroomError("อ่านข้อมูลจาก Classroom ไม่ได้") from None
        items += payload.get(key, [])
        if not payload.get("nextPageToken"):
            return items
        params["pageToken"] = payload["nextPageToken"]
    # A partial list would make the missing work look deleted.
    raise ClassroomError("ข้อมูลใน Classroom มากเกินไป")


def due_local(work: dict[str, Any], zone: tzinfo | None = None) -> str | None:
    """Convert Google's UTC deadline to local time without a time zone."""
    date = work.get("dueDate")
    if not date:
        return None
    # Google leaves out zero values, so an empty dueTime is midnight UTC.
    clock = work.get("dueTime", {"hours": 23, "minutes": 59})
    due = datetime(
        date["year"], date["month"], date["day"], clock.get("hours", 0), clock.get("minutes", 0), tzinfo=UTC
    )
    return due.astimezone(zone).replace(tzinfo=None).isoformat()


def _fetch_work(token: str, now: datetime) -> list[dict[str, Any]]:
    oldest = (now - timedelta(days=OLD_WORK_DAYS)).isoformat()
    result = []
    for course in _get_all("courses", "courses", token, studentId="me", courseStates="ACTIVE"):
        prefix = f"courses/{course['id']}/courseWork"
        submissions = _get_all(f"{prefix}/-/studentSubmissions", "studentSubmissions", token, userId="me")
        states = {item["courseWorkId"]: item.get("state", "NEW") for item in submissions}
        for work in _get_all(prefix, "courseWork", token):
            due_at = due_local(work)
            # Work without a submission was not assigned to this student.
            if work["id"] not in states or (due_at and due_at < oldest):
                continue
            link = work.get("alternateLink", "")
            result.append(
                {
                    "external_id": f"classroom:{course['id']}:{work['id']}",
                    "description": f"{work.get('title', 'ไม่มีชื่อ')} ({course.get('name', 'ไม่ทราบวิชา')})",
                    "due_at": due_at,
                    "state": states[work["id"]],
                    "link": link if link.startswith("https://classroom.google.com/") else None,
                }
            )
    return result


def _save(connection: sqlite3.Connection, work: list[dict[str, Any]]) -> int:
    """Store the full list; return how many tasks are new, changed, or gone."""
    known = {
        row["external_id"]: row
        for row in connection.execute("SELECT * FROM tasks WHERE external_id IS NOT NULL")
    }
    changed = 0
    for item in work:
        old = known.pop(item["external_id"], None)
        values = (item["description"], item["due_at"], item["link"], item["state"])
        if old and (old["description"], old["due_at"], old["link"], old["external_state"]) == values:
            continue
        status = "done" if item["state"] in FINISHED_STATES else "pending"
        if old and old["external_state"] == item["state"]:
            status = old["status"]  # The owner may have finished it by hand.
        changed += 1
        connection.execute(
            """
            INSERT INTO tasks (description, due_at, link, external_state, status, external_id)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (external_id) DO UPDATE SET
                description = excluded.description, due_at = excluded.due_at, link = excluded.link,
                external_state = excluded.external_state, status = excluded.status
            """,
            (*values, status, item["external_id"]),
        )
    gone = [row["id"] for row in known.values() if row["external_state"] != "REMOVED"]
    connection.executemany(
        "UPDATE tasks SET status = 'done', external_state = 'REMOVED' WHERE id = ?",
        [(task_id,) for task_id in gone],
    )
    # A reminder must not outlive its task.
    connection.execute(
        """
        UPDATE alert_events SET status = 'acknowledged' WHERE status = 'active' AND dedupe_key IN
            (SELECT 'deadline:' || id FROM tasks WHERE external_id IS NOT NULL AND status = 'done')
        """
    )
    return changed + len(gone)


def _set(connection: sqlite3.Connection, key: str, value: str) -> None:
    connection.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))


def _log(connection: sqlite3.Connection, action: str, details: str, status: str) -> None:
    connection.execute(
        "INSERT INTO action_log (action, details, risk_level, status, actor) VALUES (?, ?, 'LOW', ?, 'classroom')",
        (action, details, status),
    )


def sync(db_path: str | Path = DEFAULT_DB_PATH, now: datetime | None = None) -> dict[str, Any]:
    """Refresh Classroom tasks; on any failure keep the previous ones."""
    init_db(db_path)
    moment = (now or datetime.now()).replace(microsecond=0)
    execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('classroom_last_attempt', ?)",
        (moment.isoformat(),),
        db_path,
    )
    try:
        if not is_connected():
            raise ClassroomError("ยังไม่ได้เชื่อม Google Classroom")
        token = _post_token({**_credentials(), "grant_type": "refresh_token"})["access_token"]
        try:
            work = _fetch_work(token, moment)
        except (AttributeError, KeyError, TypeError, ValueError):
            raise ClassroomError("Classroom ส่งข้อมูลในรูปแบบที่อ่านไม่ได้") from None
    except ClassroomError as error:
        with get_connection(db_path) as connection:
            if status(db_path)["problem"] != str(error):
                _log(connection, "classroom_sync", str(error), "failed")
            _set(connection, "classroom_problem", str(error))
        return {"ok": False, "message": str(error)}
    with get_connection(db_path) as connection:
        changed = _save(connection, work)
        _set(connection, "classroom_last_sync", moment.isoformat())
        _set(connection, "classroom_problem", "")
        if changed:
            _log(connection, "classroom_sync", f"{changed} tasks changed", "completed")
    return {"ok": True, "message": f"ซิงก์ Classroom แล้ว เปลี่ยน {changed} งาน"}


def sync_if_due(db_path: str | Path = DEFAULT_DB_PATH, now: datetime | None = None) -> None:
    moment = now or datetime.now()
    row = fetch_one("SELECT value FROM settings WHERE key = 'classroom_last_attempt'", db_path=db_path)
    # abs() also recovers after the PC clock was set back.
    if row and abs(moment - datetime.fromisoformat(row["value"])) < timedelta(minutes=SYNC_MINUTES):
        return
    if is_connected():
        sync(db_path, moment)


def status(db_path: str | Path = DEFAULT_DB_PATH, now: datetime | None = None) -> dict[str, Any]:
    """Tell when the last good sync was and what is wrong, if anything."""
    values = {}
    for key in ("last_sync", "problem"):
        row = fetch_one("SELECT value FROM settings WHERE key = ?", (f"classroom_{key}",), db_path)
        values[key] = (row["value"] if row else None) or None
    if values["last_sync"] and not values["problem"]:
        age = (now or datetime.now()) - datetime.fromisoformat(values["last_sync"])
        if age > timedelta(hours=STALE_HOURS):
            values["problem"] = "ข้อมูล Classroom อาจเก่า"
    return values


def _wait_for_code(server: HTTPServer, state: str) -> str:
    deadline = time.monotonic() + LOGIN_SECONDS
    server.answer = None  # type: ignore[attr-defined]
    while time.monotonic() < deadline:
        server.timeout = max(0.1, deadline - time.monotonic())
        server.handle_request()
        answer = server.answer  # type: ignore[attr-defined]
        # Ignore requests that this login did not start.
        if not answer or not secrets.compare_digest(answer.get("state", [""])[0].encode(), state.encode()):
            continue
        if "code" in answer:
            return answer["code"][0]
        raise ClassroomError("คุณยังไม่ได้อนุญาต หรือโรงเรียนไม่อนุญาตให้แอปนี้อ่าน Classroom")
    raise ClassroomError("หมดเวลารอเข้าสู่ระบบ ถ้า Google แจ้งว่าแอปถูกบล็อก ต้องขอให้โรงเรียนอนุญาต")


class _CallbackHandler(BaseHTTPRequestHandler):
    timeout = 10

    def do_GET(self) -> None:
        query = parse_qs(urlsplit(self.path).query)
        if "state" in query:
            self.server.answer = query  # type: ignore[attr-defined]
        body = "<meta charset=utf-8>กลับไปดูผลที่หน้าต่าง PowerShell ได้เลย".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: Any) -> None:
        """Stay silent: the default log line contains the login code."""


def connect(
    db_path: str | Path = DEFAULT_DB_PATH, open_browser: Callable[[str], Any] = webbrowser.open
) -> dict[str, Any]:
    """Let the owner sign in with Google in a browser, then do the first sync."""
    init_db(db_path)
    credentials = _credentials()
    if not credentials["client_id"] or not credentials["client_secret"]:
        raise ClassroomError("ใส่ GOOGLE_CLIENT_ID และ GOOGLE_CLIENT_SECRET ใน .env ก่อน ดู docs/CLASSROOM.md")
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    with HTTPServer(("127.0.0.1", 0), _CallbackHandler) as server:
        redirect_uri = f"http://127.0.0.1:{server.server_port}"
        query = {
            "client_id": credentials["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "consent",
        }
        open_browser(f"{AUTH_URL}?{urlencode(query)}")
        code = _wait_for_code(server, state)
    payload = _post_token(
        {
            "client_id": credentials["client_id"],
            "client_secret": credentials["client_secret"],
            "code": code,
            "code_verifier": verifier,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }
    )
    if not set(SCOPES) <= set(payload.get("scope", "").split()) or not payload.get("refresh_token"):
        raise ClassroomError("ต้องติ๊กอนุญาตให้ดูทั้งวิชาและงานใน Classroom")
    set_key(ENV_PATH, "GOOGLE_REFRESH_TOKEN", payload["refresh_token"])
    with get_connection(db_path) as connection:
        _log(connection, "classroom_connect", "read-only", "completed")
    return sync(db_path)


def disconnect(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Withdraw access at Google, forget the token, and drop Classroom tasks."""
    init_db(db_path)
    token = _credentials()["refresh_token"]
    if not token:
        return {"ok": True, "message": "ไม่ได้เชื่อม Classroom อยู่"}
    try:
        revoked = requests.post(REVOKE_URL, data={"token": token}, timeout=REQUEST_TIMEOUT).ok
    except requests.RequestException:
        revoked = False
    unset_key(ENV_PATH, "GOOGLE_REFRESH_TOKEN")
    with get_connection(db_path) as connection:
        _save(connection, [])
        connection.execute("DELETE FROM settings WHERE key LIKE 'classroom\\_%' ESCAPE '\\'")
        _log(connection, "classroom_disconnect", f"revoked={revoked}", "completed")
    message = "ยกเลิกการเชื่อม Classroom แล้ว"
    if not revoked:
        message += " แต่ถอนสิทธิ์ที่ Google ไม่สำเร็จ ให้ลบเองที่ https://myaccount.google.com/connections"
    return {"ok": revoked, "message": message}


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only Google Classroom sync")
    parser.add_argument("command", choices=("connect", "sync", "disconnect"))
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    args = parser.parse_args()
    try:
        result = {"connect": connect, "sync": sync, "disconnect": disconnect}[args.command](args.db)
    except ClassroomError as error:
        result = {"ok": False, "message": str(error)}
    print(result["message"], file=sys.stdout if result["ok"] else sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
