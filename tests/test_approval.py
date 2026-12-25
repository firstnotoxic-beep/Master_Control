# ทดสอบวงจรคำขออนุมัติและการบันทึกผู้ตัดสินใจ
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from core.approval import approve, cancel, claim_approval, create_approval, pending
from core.db import execute, fetch_one


def test_approve_updates_action_log(tmp_path):
    db_path = tmp_path / "test.db"
    approval_id = create_approval("test_medium", "stub", "MEDIUM", db_path)
    assert len(pending(db_path)) == 1
    approve(approval_id, decided_by="tester", db_path=db_path)
    assert not pending(db_path)
    row = fetch_one("SELECT status, actor FROM action_log", db_path=db_path)
    assert row["status"] == "approved"
    assert row["actor"] == "tester"


def test_cancel_updates_request(tmp_path):
    db_path = tmp_path / "test.db"
    approval_id = create_approval("test_medium", "stub", "MEDIUM", db_path)
    cancel(approval_id, db_path=db_path)
    assert fetch_one("SELECT status FROM approvals", db_path=db_path)["status"] == "cancelled"


def _claim(approval_id, db_path, **changes):
    request = {"action": "test_medium", "risk_level": "MEDIUM", "details": "stub"} | changes
    return claim_approval(
        approval_id, **request, started_details="started", actor="test", db_path=db_path
    )


def test_concurrent_claims_start_only_once(tmp_path):
    db_path = tmp_path / "test.db"
    approval_id = create_approval("test_medium", "stub", "MEDIUM", db_path)
    approve(approval_id, db_path=db_path)
    barrier = Barrier(4)

    def claim(_):
        barrier.wait(timeout=5)
        return _claim(approval_id, db_path)

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(claim, range(4)))
    assert sum(result is not None for result in results) == 1


def test_claim_refuses_pending_or_changed_requests(tmp_path):
    db_path = tmp_path / "test.db"
    approval_id = create_approval("test_medium", "stub", "MEDIUM", db_path)
    assert _claim(approval_id, db_path) is None
    approve(approval_id, db_path=db_path)
    assert _claim(approval_id, db_path, action="other") is None
    assert _claim(approval_id, db_path, risk_level="HIGH") is None
    assert _claim(approval_id, db_path, details="changed") is None
    assert _claim(approval_id, db_path) is not None


def test_unused_approval_expires(tmp_path):
    db_path = tmp_path / "test.db"
    approval_id = create_approval("test_medium", "stub", "MEDIUM", db_path)
    approve(approval_id, db_path=db_path)
    execute(
        "UPDATE approvals SET decided_at = datetime('now', '-25 hours')", db_path=db_path
    )
    assert _claim(approval_id, db_path) is None
    assert fetch_one("SELECT status FROM approvals", db_path=db_path)["status"] == "expired"
    assert fetch_one("SELECT status FROM action_log", db_path=db_path)["status"] == "expired"
