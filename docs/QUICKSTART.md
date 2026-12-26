# Quickstart (Windows 11)

> Use Python 3.12. This is a local development quickstart; Phase 1–4 still need verification on the owner's actual Windows PC. GitHub CI is not device verification.

## 1. Create the environment

Open PowerShell in the repository folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If activation is blocked, use `.\.venv\Scripts\python.exe` instead of `python`; do not change the machine-wide execution policy just for this project.

## 2. Initialize the database and start the dashboard

```powershell
python -c "from core.db import init_db; init_db()"
python -m streamlit run app/dashboard.py
```

The database is `data/mastercontrol.db` (schema v6). The dashboard has four pages: วันนี้ (commands, tasks, alerts), เครื่อง (telemetry and modes), อนุมัติ (pending approvals), and ระบบ (Skills, config backups, and history).

Open a second PowerShell window for reminders, and keep it open:

```powershell
python -m core.scheduler
```

It reminds you about tasks with a deadline. Add one on the วันนี้ page, or run `python -m core.cli "add task Physics homework due 2026-12-30 18:00"`. For one notice at an exact time, run `python -m core.cli "remind Take medicine at 2026-12-30 20:00"`.

For reminders on your phone, set `DISCORD_WEBHOOK_URL` in `.env`. As a backup for when Discord fails, also set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. Then run `python -m core.notify` to test both, and restart the scheduler.

To start reminders without a window each time you sign in to Windows, run `python -m core.startup on`. To undo it, run `python -m core.startup off`.

To import school work, follow [CLASSROOM.md](CLASSROOM.md).

## 3. Skill CLI

The CLI delegates to the existing `core.commands.handle_command` flow:

```powershell
python -m core.cli skills
python -m core.cli "skill enable quick_note"
python -m core.cli "skill enable quick_note confirm"
python -m core.cli 'run quick_note.save {"filename":"first-note.md","title":"Hello","body":"Saved by MasterControl"}'
python -m core.cli "skill disable quick_note"
```

`skill enable NAME` previews manifest permissions. Review capabilities and risk, then use the `confirm` form. Skills are opt-in and disabled by default.

Other built-in examples (enable each Skill first):

```powershell
python -m core.cli 'run task_list.add {"description":"Review physics notes"}'
python -m core.cli 'run brain_dump.capture {"text":"Remember this idea"}'
python -m core.cli 'run daily_report.generate {}'
```

Use `python -m core.cli --db path\to\test.db status` to select a separate database. The CLI prints JSON and returns non-zero for rejected/failed commands.

## 4. Approvals

The built-in examples above are SAFE/LOW and normally need no approval. MEDIUM and HIGH actions require explicit approval; CRITICAL actions are refused. To create a test approval request:

```powershell
python -m core.cli "test medium"
```

Open the **อนุมัติ** page of the dashboard to approve or cancel it. Approval-gated Skill actions are executed by the existing dashboard approval handler after approval.

## 5. Data folders and demo

- `data/mastercontrol.db`: SQLite database.
- `data/notes/`: `quick_note` Markdown notes.
- `data/tasks/tasks.md`: `task_list` data.
- `data/brain_dump/`: append-only Brain Dump notes.
- `data/reports/`: daily reports.
- `data/logs/`: fallback Skill failure log.
- `config/skills.toml`: enabled-Skill list; no Skills are enabled by default.

Run `python -m scripts.demo` to enable and exercise all four example Skills in a temporary directory with a temporary database. The temporary workspace is removed on exit.

**Security:** Skills run as Python code in the MasterControl process; they are not an OS sandbox. Review Skill source before enabling it. Do not put secrets in notes or demo content.

More: [STATUS](STATUS.md) · [Skills](SKILLS.md) · [Security](SECURITY.md) · [Master plan](THE_GRID_MASTER_PLAN.md)
