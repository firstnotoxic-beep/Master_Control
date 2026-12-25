# ทดสอบการซิงก์ Classroom ด้วยคำตอบจำลองของ Google
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import requests

from core import classroom
from core.db import execute, fetch_all, fetch_one, init_db

NOW = datetime(2026, 12, 25, 12, 0)
THAI = timezone(timedelta(hours=7))


def reply(payload, status=200):
    def raise_for_status():
        if status >= 400:
            raise requests.HTTPError("secret-url")

    return SimpleNamespace(
        ok=status < 400, status_code=status, json=lambda: payload, raise_for_status=raise_for_status
    )


class FakeGoogle:
    def __init__(self):
        self.work = {
            "w1": {"title": "รายงาน", "dueDate": {"year": 2026, "month": 12, "day": 27}},
            "w2": {"title": "อ่านบท 3"},
            "w3": {"title": "งานเก่ามาก", "dueDate": {"year": 2026, "month": 1, "day": 1}},
            "w4": {"title": "ของคนอื่น"},
        }
        self.states = {"w1": "CREATED", "w2": "NEW", "w3": "NEW"}
        self.token = reply({"access_token": "secret-access"})
        self.api_status = 200

    def post(self, _url, data, timeout):
        assert timeout
        return self.token

    def get(self, url, params, headers, timeout):
        assert headers["Authorization"] == "Bearer secret-access"
        if self.api_status != 200:
            return reply({}, self.api_status)
        if url.endswith("/studentSubmissions"):
            items = [{"courseWorkId": key, "state": value} for key, value in self.states.items()]
            return reply({"studentSubmissions": items})
        if url.endswith("/courseWork"):
            ids = sorted(self.work)
            page = int(params.get("pageToken", 0))
            body = {"courseWork": [{"id": key, **self.work[key]} for key in ids[page:page + 2]]}
            if page + 2 < len(ids):
                body["nextPageToken"] = str(page + 2)
            return reply(body)
        return reply({"courses": [{"id": "c1", "name": "ประวัติศาสตร์"}]})


@pytest.fixture
def google(monkeypatch, isolated_google_settings):
    isolated_google_settings.write_text(
        "GOOGLE_CLIENT_ID=id\nGOOGLE_CLIENT_SECRET=s\nGOOGLE_REFRESH_TOKEN=secret-refresh\n",
        encoding="utf-8",
    )
    fake = FakeGoogle()
    monkeypatch.setattr(classroom.requests, "post", fake.post)
    monkeypatch.setattr(classroom.requests, "get", fake.get)
    return fake


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "db.sqlite"
    init_db(path)
    return path


def open_names(db):
    rows = fetch_all("SELECT description FROM tasks WHERE status = 'pending' ORDER BY id", db_path=db)
    return [row["description"] for row in rows]


@pytest.mark.parametrize(
    ("work", "expected"),
    [
        ({}, None),
        ({"dueDate": {"year": 2026, "month": 12, "day": 31}, "dueTime": {"hours": 16, "minutes": 59}},
         "2026-12-31T23:59:00"),
        ({"dueDate": {"year": 2026, "month": 12, "day": 31}, "dueTime": {"hours": 18}}, "2027-01-01T01:00:00"),
        ({"dueDate": {"year": 2026, "month": 12, "day": 31}, "dueTime": {}}, "2026-12-31T07:00:00"),
    ],
)
def test_deadlines_become_thai_local_time(work, expected):
    assert classroom.due_local(work, THAI) == expected


def test_sync_reads_every_page_and_skips_old_or_unassigned_work(google, db):
    assert classroom.sync(db, NOW)["ok"] is True
    assert open_names(db) == ["รายงาน (ประวัติศาสตร์)", "อ่านบท 3 (ประวัติศาสตร์)"]
    classroom.sync(db, NOW)
    assert len(fetch_all("SELECT id FROM tasks", db_path=db)) == 2


def test_status_follows_classroom_and_keeps_the_owners_choice(google, db):
    classroom.sync(db, NOW)
    execute("UPDATE tasks SET status = 'done' WHERE description LIKE 'อ่าน%'", db_path=db)
    google.states["w1"] = "TURNED_IN"
    google.work["w2"]["title"] = "อ่านบท 4"
    classroom.sync(db, NOW)
    assert open_names(db) == []
    google.states["w1"] = "RECLAIMED_BY_STUDENT"
    classroom.sync(db, NOW)
    assert open_names(db) == ["รายงาน (ประวัติศาสตร์)"]


def test_deleted_work_closes_with_its_reminder_but_local_tasks_stay(google, db):
    execute("INSERT INTO tasks (description) VALUES ('ของฉัน')", db_path=db)
    classroom.sync(db, NOW)
    task_id = fetch_one("SELECT id FROM tasks WHERE description LIKE 'รายงาน%'", db_path=db)["id"]
    execute(
        "INSERT INTO alert_events (dedupe_key, level, title, message, first_seen, event_date)"
        " VALUES (?, 'Normal', '', '', '', '')", (f"deadline:{task_id}",), db,
    )
    del google.work["w1"]
    classroom.sync(db, NOW)
    assert open_names(db) == ["ของฉัน", "อ่านบท 3 (ประวัติศาสตร์)"]
    assert fetch_one("SELECT status FROM alert_events", db_path=db)["status"] == "acknowledged"


def test_withdrawn_access_keeps_tasks_and_reports_the_problem_without_secrets(google, db, monkeypatch):
    classroom.sync(db, NOW)
    google.token = reply({"error": "invalid_grant"}, 400)
    assert classroom.sync(db, NOW + timedelta(hours=1))["ok"] is False
    assert len(open_names(db)) == 2
    state = classroom.status(db, NOW)
    assert state == {"last_sync": NOW.isoformat(), "problem": classroom.RECONNECT}

    def offline(*_args, **_options):
        raise requests.ConnectionError("https://x/?token=secret-refresh")

    monkeypatch.setattr(classroom.requests, "post", offline)
    classroom.sync(db, NOW)
    stored = [tuple(row) for table in ("settings", "action_log") for row in fetch_all(f"SELECT * FROM {table}", db_path=db)]
    assert "secret" not in str(stored)


@pytest.mark.parametrize("api_status", [403, 500])
def test_failed_read_changes_no_task(google, db, api_status):
    classroom.sync(db, NOW)
    google.api_status = api_status
    assert classroom.sync(db, NOW)["ok"] is False
    assert len(open_names(db)) == 2


def test_old_data_is_reported(google, db):
    classroom.sync(db, NOW)
    assert classroom.status(db, NOW + timedelta(hours=1))["problem"] is None
    assert "อาจเก่า" in classroom.status(db, NOW + timedelta(hours=4))["problem"]


def test_scheduler_sync_runs_at_most_every_30_minutes(google, db, monkeypatch):
    calls = []
    real_sync = classroom.sync
    monkeypatch.setattr(classroom, "sync", lambda *args: calls.append(1) or real_sync(*args))
    for minutes in (0, 10, 29, 31):
        classroom.sync_if_due(db, NOW + timedelta(minutes=minutes))
    assert len(calls) == 2


def test_nothing_is_sent_when_not_connected(db, monkeypatch):
    monkeypatch.setattr(classroom.requests, "post", lambda *_a, **_k: pytest.fail("network used"))
    classroom.sync_if_due(db, NOW)
    with pytest.raises(classroom.ClassroomError):
        classroom.connect(db, open_browser=pytest.fail)


def test_disconnect_forgets_the_token_and_classroom_tasks(google, db, isolated_google_settings):
    execute("INSERT INTO tasks (description) VALUES ('ของฉัน')", db_path=db)
    classroom.sync(db, NOW)
    google.token = reply({})
    assert classroom.disconnect(db)["ok"] is True
    assert "secret-refresh" not in isolated_google_settings.read_text(encoding="utf-8")
    assert open_names(db) == ["ของฉัน"]
    assert classroom.status(db) == {"last_sync": None, "problem": None}
