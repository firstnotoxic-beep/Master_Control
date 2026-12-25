# ทดสอบ Skill Framework ด้วยฐานข้อมูลและไฟล์จำลอง
import json
import sys
from pathlib import Path

import pytest

from core import skills
from core.approval import approve, create_approval
from core.db import execute, fetch_one
from core.permissions import RiskLevel, minimum_risk_for_capabilities
from core.skills import SkillRegistry, execute_approved_skill


def make_skill(root: Path, name: str, *, risk="SAFE", capabilities=None, body=None):
    folder = root / name
    folder.mkdir(parents=True)
    caps = capabilities if capabilities is not None else ["notify"]
    manifest = f"""
name = "{name}"
version = "1.0.0"
description = "Test skill"
enabled-by-default = false

[[actions]]
id = "go"
description = "Test action"
risk = "{risk}"
capabilities = {json.dumps(caps)}

[actions.params]
value = "str"
"""
    (folder / "skill.toml").write_text(manifest, encoding="utf-8")
    source = body or """
def run(action_id, params):
    return {"ok": True, "message": params.value, "verified": False}

def verify(action_id, params, result):
    return result["message"] == params.value
"""
    (folder / "skill.py").write_text(source, encoding="utf-8")
    return folder


def write_config(path: Path, names):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("enabled = " + json.dumps(names) + "\n", encoding="utf-8")


def test_disabled_skill_never_loads(tmp_path):
    root = tmp_path / "skills"
    folder = make_skill(root, "quiet")
    (folder / "skill.py").write_text("raise RuntimeError('must not import')", encoding="utf-8")
    registry = SkillRegistry(root, tmp_path / "config" / "skills.toml", tmp_path / "db.sqlite")
    assert "quiet" not in registry._loaded
    assert "mastercontrol_skill_quiet" not in sys.modules
    assert not registry.list_skills()[0]["enabled"]


def test_broken_manifest_is_skipped(tmp_path):
    root = tmp_path / "skills"
    folder = root / "broken"
    folder.mkdir(parents=True)
    (folder / "skill.toml").write_text("this is not valid = [", encoding="utf-8")
    config = tmp_path / "skills.toml"
    write_config(config, ["broken"])
    registry = SkillRegistry(root, config, tmp_path / "db.sqlite")
    assert "broken" not in registry._loaded
    assert "broken" in registry._errors


def test_capability_risk_cannot_be_lowered():
    assert minimum_risk_for_capabilities(["file_delete"], RiskLevel.SAFE) == RiskLevel.HIGH
    assert minimum_risk_for_capabilities(["process_control"], RiskLevel.LOW) == RiskLevel.MEDIUM


def test_medium_skill_requires_approval(tmp_path):
    root = tmp_path / "skills"
    make_skill(root, "moderate", risk="MEDIUM", capabilities=["process_control"])
    config = tmp_path / "skills.toml"
    write_config(config, ["moderate"])
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(root, config, db)
    prepared = registry.prepare_action("moderate", "go", {"value": "ok"})
    result = registry.execute_action(prepared)
    assert result["approval_required"] is True
    approval_id = create_approval(prepared.action_key, prepared.approval_details(), prepared.risk.value, db)
    approve(approval_id, db_path=db)
    result = registry.execute_action(prepared, approval_id)
    assert result == {"ok": True, "message": "ok", "verified": True}



def test_execute_revalidates_prepared_action_and_stored_approval(tmp_path):
    root = tmp_path / "skills"
    source = """
def run(action_id, params):
    raise AssertionError("untrusted action must not execute")

def verify(action_id, params, result):
    return False
"""
    make_skill(root, "secure", risk="MEDIUM", capabilities=["process_control"], body=source)
    config = tmp_path / "skills.toml"
    write_config(config, ["secure"])
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(root, config, db)
    prepared = registry.prepare_action("secure", "go", {"value": "safe"})

    forged = prepared.__class__(
        skill_name=prepared.skill_name,
        action_id=prepared.action_id,
        action_key=prepared.action_key,
        params=prepared.params,
        risk=RiskLevel.SAFE,
        capabilities=prepared.capabilities,
    )
    rejected = registry.execute_action(forged)
    assert rejected["ok"] is False
    assert "Prepared action rejected" in rejected["message"]

    approval_id = create_approval(
        prepared.action_key, prepared.approval_details(), prepared.risk.value, db
    )
    approve(approval_id, db_path=db)
    execute(
        "UPDATE action_log SET details = ? WHERE id = "
        "(SELECT action_log_id FROM approvals WHERE id = ?)",
        ('{"skill_name":"secure","action_id":"go","params":{"value":"tampered"}}',
         approval_id),
        db,
    )
    rejected = registry.execute_action(prepared, approval_id)
    assert rejected["ok"] is False
    assert "Approved parameters do not match" in rejected["message"]


def approved_skill(tmp_path):
    root = tmp_path / "skills"
    source = """
RUNS = []

def run(action_id, params):
    RUNS.append(params.value)
    return {"ok": True, "message": "ok", "verified": False}

def verify(action_id, params, result):
    return True
"""
    make_skill(root, "once", risk="MEDIUM", capabilities=["process_control"], body=source)
    config = tmp_path / "skills.toml"
    write_config(config, ["once"])
    db = tmp_path / "db.sqlite"
    registries = [SkillRegistry(root, config, db) for _ in range(2)]
    prepared = registries[0].prepare_action("once", "go", {"value": "x"})
    approval_id = create_approval(
        prepared.action_key, prepared.approval_details(), prepared.risk.value, db
    )
    approve(approval_id, db_path=db)
    return registries, prepared, approval_id, db


def test_replayed_approval_is_refused_and_keeps_the_original_log(tmp_path):
    registries, prepared, approval_id, db = approved_skill(tmp_path)
    assert registries[0].execute_action(prepared, approval_id)["ok"] is True
    before = dict(fetch_one("SELECT * FROM action_log WHERE id = 1", db_path=db))
    assert before["status"] == "completed"
    assert registries[1].execute_action(prepared, approval_id)["ok"] is False
    assert execute_approved_skill(approval_id, db)["ok"] is False
    assert dict(fetch_one("SELECT * FROM action_log WHERE id = 1", db_path=db)) == before
    refused = fetch_one("SELECT details FROM action_log WHERE status = 'refused'", db_path=db)
    assert json.loads(refused["details"])["approval_id"] == approval_id


def test_skill_stops_when_another_caller_claims_the_approval_first(tmp_path, monkeypatch):
    registries, prepared, approval_id, _db = approved_skill(tmp_path)
    first, second = registries
    real_claim = skills.claim_approval
    claims = []

    def racing_claim(*args):
        claims.append(args)
        if len(claims) == 1:
            assert second.execute_action(prepared, approval_id)["ok"] is True
        return real_claim(*args)

    monkeypatch.setattr(skills, "claim_approval", racing_claim)
    result = first.execute_action(prepared, approval_id)
    assert result["message"] == "Approval expired or was already used"
    assert first._loaded["once"][1] is None
    assert len(second._loaded["once"][1].RUNS) == 1


def test_skill_code_is_not_imported_until_an_approved_run_starts(tmp_path):
    marker = tmp_path / "imported.txt"
    source = f"""
from pathlib import Path
Path({str(marker)!r}).write_text("imported", encoding="utf-8")

def run(action_id, params):
    return {{"ok": True, "message": "ok"}}

def verify(action_id, params, result):
    return True
"""
    make_skill(tmp_path / "skills", "late", risk="MEDIUM", body=source)
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(tmp_path / "skills", tmp_path / "skills.toml", db)
    assert registry.enable("late")["ok"] is True
    registry.list_skills()
    prepared = registry.prepare_action("late", "go", {"value": "x"})
    approval_id = create_approval(prepared.action_key, prepared.approval_details(), "MEDIUM", db)
    assert registry.execute_action(prepared)["ok"] is False
    assert registry.execute_action(prepared, approval_id)["ok"] is False
    assert not marker.exists()
    approve(approval_id, db_path=db)
    assert registry.execute_action(prepared, approval_id)["ok"] is True
    assert marker.exists()


def test_skill_without_verify_cannot_be_enabled(tmp_path):
    make_skill(tmp_path / "skills", "half", body="def run(action_id, params):\n    return None\n")
    registry = SkillRegistry(tmp_path / "skills", tmp_path / "skills.toml", tmp_path / "db.sqlite")
    result = registry.enable("half")
    assert result["ok"] is False
    assert "verify" in result["message"]


def test_skill_exception_is_caught_and_logged(tmp_path):
    root = tmp_path / "skills"
    source = """
def run(action_id, params):
    raise RuntimeError("expected test exception")

def verify(action_id, params, result):
    return False
"""
    make_skill(root, "broken_run", body=source)
    config = tmp_path / "skills.toml"
    write_config(config, ["broken_run"])
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(root, config, db)
    prepared = registry.prepare_action("broken_run", "go", {"value": "x"})
    result = registry.execute_action(prepared)
    assert result["ok"] is False
    assert fetch_one("SELECT status FROM action_log ORDER BY id DESC", db_path=db)["status"] == "failed"



def test_failed_enable_rolls_back_config_module_state_and_logs(tmp_path):
    root = tmp_path / "skills"
    make_skill(root, "fails_enable", body="def run(:\n")
    config = tmp_path / "skills.toml"
    write_config(config, [])
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(root, config, db)

    result = registry.enable("fails_enable")

    assert result["ok"] is False
    assert "fails_enable" not in config.read_text(encoding="utf-8")
    assert "fails_enable" not in registry._loaded
    assert "mastercontrol_skill_fails_enable" not in sys.modules
    state = fetch_one(
        "SELECT enabled FROM skill_state WHERE name = 'fails_enable'", db_path=db
    )
    assert state["enabled"] == 0
    log = fetch_one(
        "SELECT status FROM action_log WHERE action = 'skill.fails_enable.enable' "
        "ORDER BY id DESC",
        db_path=db,
    )
    assert log["status"] == "failed"


def test_failed_run_disables_skill_and_keeps_failure_log(tmp_path):
    root = tmp_path / "skills"
    make_skill(root, "fails_run", body="def run(action_id, params):\n    return None\ndef verify(action_id, params, result):\n    return False\n")
    config = tmp_path / "skills.toml"
    write_config(config, ["fails_run"])
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(root, config, db)
    prepared = registry.prepare_action("fails_run", "go", {"value": "x"})

    result = registry.execute_action(prepared)

    assert result["ok"] is False
    assert "fails_run" not in config.read_text(encoding="utf-8")
    assert "fails_run" not in registry._loaded
    state = fetch_one(
        "SELECT enabled FROM skill_state WHERE name = 'fails_run'", db_path=db
    )
    assert state["enabled"] == 0
    log = fetch_one(
        "SELECT status FROM action_log WHERE action = ? ORDER BY id DESC",
        (prepared.action_key,),
        db,
    )
    assert log["status"] == "failed"

def test_action_log_failure_blocks_execution_and_disables_skill(tmp_path, monkeypatch):
    from core import skills

    root = tmp_path / "skills"
    marker = tmp_path / "executed.txt"
    source = (
        "from pathlib import Path\n"
        + "def run(action_id, params):\n"
        + f"    Path({str(marker)!r}).write_text('ran', encoding='utf-8')\n"
        + "    return {'ok': True, 'message': 'ran'}\n"
        + "def verify(action_id, params, result): return True\n"
    )
    make_skill(root, "log_guard", body=source)
    config = tmp_path / "skills.toml"
    write_config(config, ["log_guard"])
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(root, config, db)
    prepared = registry.prepare_action("log_guard", "go", {"value": "x"})
    fallback_path = tmp_path / "skill-failures.log"
    monkeypatch.setattr(skills, "DEFAULT_FAILURE_LOG_PATH", fallback_path)

    def fail_action_log(*args, **kwargs):
        raise OSError("simulated action-log database failure")

    monkeypatch.setattr(registry, "_write_run_log", fail_action_log)
    result = registry.execute_action(prepared)

    assert result["ok"] is False
    assert not marker.exists()
    assert "log_guard" not in registry._loaded
    assert "log_guard" not in config.read_text(encoding="utf-8")
    assert fallback_path.exists()
    assert "Execution blocked before Skill code ran" in fallback_path.read_text(encoding="utf-8")


def test_quick_note_rejects_path_traversal(tmp_path, monkeypatch):
    from skills.quick_note import skill

    monkeypatch.setattr(skill, "NOTES_ROOT", tmp_path / "notes")
    with pytest.raises(ValueError):
        skill._path("../outside.md")
    with pytest.raises(ValueError):
        skill._path("folder/note.md")



def test_quick_note_rejects_symlink_and_writes_inside_notes_root(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from skills.quick_note import skill

    notes = tmp_path / "notes"
    outside = tmp_path / "outside.md"
    outside.write_text("do not overwrite", encoding="utf-8")
    monkeypatch.setattr(skill, "NOTES_ROOT", notes)
    notes.mkdir()

    link = notes / "linked.md"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable on this runner")

    with pytest.raises(ValueError, match="symlinks"):
        skill._path("linked.md")
    with pytest.raises(ValueError, match="symlinks"):
        skill.run(
            "save",
            SimpleNamespace(filename="linked.md", title="bad", body="overwrite"),
        )
    assert outside.read_text(encoding="utf-8") == "do not overwrite"

    result = skill.run(
        "save",
        SimpleNamespace(filename="safe.md", title="safe", body="inside"),
    )
    saved = notes / "safe.md"
    assert result["ok"] is True
    assert saved.resolve().is_relative_to(notes.resolve())
    assert not saved.is_symlink()
    assert saved.read_text(encoding="utf-8") == "# safe\n\ninside\n"


def test_quick_note_rechecks_final_path_and_rejects_reparse_points(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from skills.quick_note import skill

    notes = tmp_path / "notes"
    outside = tmp_path / "outside.md"
    outside.write_text("keep safe", encoding="utf-8")
    notes.mkdir()
    monkeypatch.setattr(skill, "NOTES_ROOT", notes)

    if hasattr(Path, "is_junction"):
        original_is_junction = Path.is_junction
        monkeypatch.setattr(
            Path,
            "is_junction",
            lambda path: path.name == "junction.md" or original_is_junction(path),
        )
        with pytest.raises(ValueError, match="reparse point"):
            skill._path("junction.md")

    def replace_with_symlink(source, destination):
        try:
            Path(destination).symlink_to(outside)
        except (OSError, NotImplementedError):
            pytest.skip("symlink creation is unavailable on this runner")
        Path(source).unlink()

    monkeypatch.setattr(skill.os, "replace", replace_with_symlink)
    with pytest.raises(ValueError, match="final note path"):
        skill.run(
            "save",
            SimpleNamespace(filename="raced.md", title="race", body="must reject"),
        )
    assert outside.read_text(encoding="utf-8") == "keep safe"


def test_disable_command_does_not_import_enabled_skill(tmp_path, monkeypatch):
    from core import skills
    from core.commands import handle_command

    root = tmp_path / "skills"
    marker = tmp_path / "imported.txt"
    source = (
        "from pathlib import Path\n"
        + f"Path({str(marker)!r}).write_text('imported', encoding='utf-8')\n"
        + "def run(action_id, params): return {'ok': True, 'message': 'ok'}\n"
        + "def verify(action_id, params, result): return True\n"
    )
    make_skill(root, "quiet_disable", body=source)
    config = tmp_path / "config" / "skills.toml"
    write_config(config, ["quiet_disable"])
    db = tmp_path / "db.sqlite"
    monkeypatch.setattr(skills, "DEFAULT_CONFIG_PATH", config)
    skills.init_db(db)

    result = handle_command("skill disable quiet_disable", db)

    assert result["ok"] is True
    assert not marker.exists()
    assert "quiet_disable" not in config.read_text(encoding="utf-8")
    state = fetch_one(
        "SELECT enabled FROM skill_state WHERE name = 'quiet_disable'", db_path=db
    )
    assert state["enabled"] == 0

def test_enable_persists_in_skill_state(tmp_path):
    root = tmp_path / "skills"
    make_skill(root, "enable_me")
    config = tmp_path / "config" / "skills.toml"
    db = tmp_path / "db.sqlite"
    registry = SkillRegistry(root, config, db)
    preview = registry.preview("enable_me")
    assert preview["actions"][0]["final_risk"] == "SAFE"
    result = registry.enable("enable_me")
    assert result["ok"] is True
    row = fetch_one("SELECT enabled, version FROM skill_state WHERE name = 'enable_me'", db_path=db)
    assert row["enabled"] == 1
    assert row["version"] == "1.0.0"


def test_action_preview_includes_target_risk_and_approval_requirement(tmp_path):
    root = tmp_path / "skills"
    folder = make_skill(root, "previewable", risk="SAFE", capabilities=["process_control"])
    manifest_path = folder / "skill.toml"
    manifest = manifest_path.read_text(encoding="utf-8")
    manifest_path.write_text(
        manifest.replace(
            'capabilities = ["process_control"]',
            'capabilities = ["process_control"]\ntarget_paths = ["data/tasks/tasks.md"]',
        ),
        encoding="utf-8",
    )
    config = tmp_path / "config" / "skills.toml"
    write_config(config, ["previewable"])
    registry = SkillRegistry(root, config, tmp_path / "db.sqlite")

    skill_preview = registry.preview("previewable")["actions"][0]
    action_preview = registry.preview_action(
        "previewable", "go", {"value": "safe"}
    )

    assert skill_preview["declared_risk"] == "SAFE"
    assert skill_preview["final_risk"] == "MEDIUM"
    assert skill_preview["approval_required"] is True
    assert skill_preview["target_paths"] == ["data/tasks/tasks.md"]
    assert action_preview["capabilities"] == ["process_control"]
    assert action_preview["risk"] == "MEDIUM"
    assert action_preview["approval_required"] is True
    assert action_preview["target_paths"] == ["data/tasks/tasks.md"]


def test_manifest_preview_rejects_target_path_traversal(tmp_path):
    root = tmp_path / "skills"
    folder = make_skill(root, "bad_target")
    manifest_path = folder / "skill.toml"
    manifest = manifest_path.read_text(encoding="utf-8")
    manifest_path.write_text(
        manifest.replace(
            'capabilities = ["notify"]',
            'capabilities = ["notify"]\ntarget_paths = ["data/../outside.txt"]',
        ),
        encoding="utf-8",
    )
    registry = SkillRegistry(root, tmp_path / "config" / "skills.toml", tmp_path / "db.sqlite")

    with pytest.raises(ValueError):
        registry.preview("bad_target")
