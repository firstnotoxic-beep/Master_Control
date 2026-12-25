<!-- วิธีต่อ OpenClaw กับ MasterControl แบบอ่านอย่างเดียว -->
# OpenClaw integration (read-only trial)

OpenClaw is the chat window. MasterControl keeps permissions, approvals, and the audit log. The owner approves requests only in the MasterControl dashboard.

## What OpenClaw can read

`python -m core.mcp_server` is a local MCP server over stdio. It opens no network port, and SQLite opens its database read-only.

| Tool | Returns |
|---|---|
| `list_open_tasks` | Unfinished local tasks and deadlines |
| `list_active_alerts` | Alerts. Text of alerts that may quote private messages is hidden |
| `list_pending_approvals` | Action name, risk, and time. Request contents are not included |
| `get_machine_status` | CPU, RAM, and GPU values. Program names are not included |

No tool can change, request, or approve anything. Results go to the model that OpenClaw uses, so **a cloud model receives the task descriptions**. Reads are not written to the audit log.

## Lock OpenClaw first

By default, OpenClaw can run commands on its host without asking, which bypasses MasterControl. `config/openclaw.example.json` stops this:

- `gatewayPolicy.allow` is a hard limit that lists only the four tools above.
- `deny`, `exec`, and `elevated` turn off shell, file, browser, and automation tools.
- `bind: loopback` keeps the Gateway on this PC.

Merge it into an existing `openclaw.json`; do not overwrite that file. Replace both `CHANGE_ME` paths, then run:

```powershell
openclaw config validate
openclaw mcp probe mastercontrol
openclaw security audit
```

`mcp probe` works only while the Gateway is stopped.

`gatewayPolicy` does not limit native Codex tools or programs that a CLI harness runs. During the trial, use only a normal API model provider. Do not enable Windows node mode, extra plugins, or chat channels.

## Decision gate (master plan §6.3): PARTIAL

Tested on 2026-12-25 with OpenClaw 2026.12.20 on Linux, sample data, and a scripted fake model:

| Check | Default config | Locked config |
|---|---|---|
| Read tasks through MasterControl | Works | Works |
| Model calls `exec` | **Command ran without a prompt** | Blocked |
| Model calls `exec` through `dispatch_action` | Not tested | Blocked |

Not tested: Windows, a real model, the Control UI, plugins, CPU/RAM use while idle or gaming, updates, and rollback. Do not add action tools until these pass.
