# Skill Framework

Skills are local Python extensions and are disabled unless explicitly enabled by the owner. Review every Skill source file before enabling it. A Skill runs in the same Python process as MasterControl and is not an OS sandbox. Declared capabilities are permission metadata, not isolation.

## Manifest and code template

Use `skill.toml` with these fields:

```toml
name = "my_skill"
version = "1.0.0"
description = "A short explanation."
enabled-by-default = false

[[actions]]
id = "save"
description = "Save a note."
risk = "SAFE"
capabilities = ["file_write"]

[actions.params]
filename = "str"
```

Parameter types supported by the framework are `str`, `int`, `float`, and `bool`. All declared parameters are required; undeclared fields are rejected.

The Python module must provide `run(action_id, params)` and `verify(action_id, params, result)`. Return a mapping with `ok`, `message`, and `verified`. The framework validates the mapping and calls verification separately. Define both with `def` at the top level of `skill.py`: enabling a Skill checks this without running the file. Skill code is imported only when an authorised action starts.

## Risk floors

| Capability | Minimum risk |
|---|---|
| file_read | LOW |
| file_write | SAFE |
| file_delete | HIGH |
| process_control | MEDIUM |
| network | LOW |
| notify | SAFE |
| system_setting | HIGH |

The framework raises lower declared risks automatically. MEDIUM and higher require approval; CRITICAL actions are refused.

Commands: `skills`, `skill enable NAME` (preview), `skill enable NAME confirm` (confirm), `skill disable NAME`, and `run NAME.ACTION {"field":"value"}`.

A Skill is Python code running in the same process as MasterControl, not an operating-system sandbox. Capability declarations are permission metadata, not isolation. Review all source files and enable only trusted Skills.

## Task List Skill

The optional `task_list` Skill stores its Markdown data in `data/tasks/tasks.md`.
It supports the existing generic Skill CLI and dashboard controls; it does not add a
separate dashboard layout. The Skill remains disabled until explicitly enabled.

Commands after reviewing and enabling the Skill:

- `run task_list.add {"description":"Finish physics homework"}`
- `run task_list.list {}`
- `run task_list.done {"task_id":1}`
- `run task_list.remove {"task_id":1}`

All write operations use the `file_write` capability and rewrite the Markdown file
atomically. Removing a task removes its entry by rewriting the file; it does not
request the higher-risk `file_delete` capability. The list action uses `file_read`
and therefore receives the framework's LOW risk floor. None of these actions
requires approval because their final risk is below MEDIUM.

## Brain Dump Skill

The optional `brain_dump` Skill captures free-text notes as separate, timestamped
Markdown files under `data/brain_dump/`. Captures are append-only: existing notes
are not edited or deleted. The Skill has no network capability and remains disabled
until explicitly enabled.

Commands after reviewing and enabling the Skill:

- `run brain_dump.capture {"text":"A thought to remember"}`
- `run brain_dump.list {"limit":10}`
- `run brain_dump.search {"keyword":"idea"}`

Capture accepts 1–5,000 characters. List accepts 1–20 for its latest-N limit.
Search is case-insensitive and requires a non-empty keyword. Capture uses only
`file_write` (SAFE); list and search use only `file_read` (LOW). The implementation
reuses the quick_note/task_list-style symlink, junction, reparse-point, resolved-path,
and post-write checks. The framework's action-log preflight must succeed before any
Skill action executes.


## Daily Report Skill

The optional daily_report Skill reads the local task list, date-matched Brain Dump
notes, and the SQLite action_log, then writes a Markdown report to
data/reports/YYYY-MM-DD.md. Re-running the same date overwrites that date's
report; source files and database records are read-only.

Commands after reviewing and enabling the Skill:

- run daily_report.generate {} — generate today's report (machine-local date).
- run daily_report.generate_for_date {"date":"2026-11-05"} — generate a selected date.

The task list has no per-task date metadata, so its section is explicitly a current
snapshot at report time rather than historical activity for the selected date.
Missing or empty source data is shown as ไม่มีข้อมูล (no data). Both actions use
only file_read and file_write, giving them a LOW final risk floor; no network
capability is declared. The generic Skill pages and CLI registry expose the Skill;
no dashboard layout is added.
