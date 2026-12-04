# Employee Daily Check-in Automation

An automated weekday check-in for Heirs Technology:

1. **n8n** starts at **4:00 PM (Africa/Lagos)**.
2. **Python** reads the employee workbook, validates every row, and writes a
   local JSON dispatch file.
3. **n8n** creates a 1:1 Microsoft Teams chat with each employee and sends a
   personalized check-in message.
4. **n8n** later reads only those chats and stores employee replies in a local
   structured file.

Employee data stays on this computer. Nothing in this repository sends data to
a third party on its own, and the standalone dashboard is no longer being
developed.

> **Status: the Teams send and reply stages are not yet validated against a
> Microsoft 365 tenant.** The Python data/storage layer and the workflow files
> are tested locally. Follow
> [`docs/N8N_SETUP.md`](docs/N8N_SETUP.md) and test with one account before
> activating anything for real employees.

---

## Dashboard (design preview)

`dashboard/` is the web UI for the Work Intelligence platform: role-based
overviews (Employee, Manager, PMO · COO), the daily check-in form, check-in
responses, the weekly timesheet, and the four-stage approval queue. It runs on
**synthetic data** (`dashboard/src/data/mock.ts`) and is not yet connected to
the automation.

```bash
cd dashboard
npm install
npm run dev        # http://127.0.0.1:5173
```

Stack: Vite, React, TypeScript, Tailwind CSS v4, lucide icons. Charts are
plain SVG components in `src/components/charts.tsx`. What still has to be
connected (Teams bot, backend API, NVIDIA enrichment) is in
[`docs/WIRING.md`](docs/WIRING.md).

---

## Project files

| Path | Purpose |
| --- | --- |
| `employee_service.py` | Existing reusable Excel loader, validator, message builder, CLI, and retired local preview. |
| `checkin_automation/` | New automation package: prepare, record, store, log, and initialize state. |
| `checkin_automation/prepare_dispatch.py` | Reads the workbook and writes `data/dispatch-latest.json`. |
| `checkin_automation/record_dispatch.py` | Records sent/failed Teams attempts and maintains `chat-map.json`. |
| `checkin_automation/record_response.py` | Matches employee replies to employees and appends `responses.jsonl`. |
| `checkin_automation/record_error.py` | Stores sanitized n8n workflow failures in `errors.jsonl`. |
| `checkin_automation/init_state.py` | Creates the local `data/` files safely. |
| `checkin_automation/storage.py` | JSON Lines de-duplication, file locking, atomic writes, redaction. |
| `checkin_automation/logging_config.py` | Console + rotating `data/logs/automation.log`. |
| `n8n/daily-checkin-dispatch.json` | Importable 4 PM dispatch workflow. |
| `n8n/daily-checkin-collect.json` | Importable reply-collection workflow. |
| `n8n/error-handler.json` | Importable global Error Trigger workflow. |
| `tests/` | `unittest` suite; no n8n or Teams account required. |
| `docs/N8N_SETUP.md` | Full setup, Entra app registration, testing, and troubleshooting. |

---

## Quick start

Use Python 3.10+.

```powershell
cd C:\Users\FavourKemele\employee-checkin
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create the local state files once:

```powershell
python -m checkin_automation.init_state
```

Run the Python data stage without sending anything:

```powershell
python -m checkin_automation.prepare_dispatch `
  --file "C:\Users\FavourKemele\Downloads\UPDATED LIST.xlsx" `
  --out "C:\Users\FavourKemele\employee-checkin\data\dispatch-latest.json" `
  --timezone Africa/Lagos
```

Expected result:

```text
[prepare] {"status": "ready", "checkin_date": "2026-12-03", "employee_count": 126, "row_error_count": 0, ...}
```

The last verified run against `UPDATED LIST.xlsx` found **126 valid employees
and 0 row errors**. That workbook is never copied into the repository; it stays
where HR controls it.

Run the tests:

```powershell
python -m unittest discover -s tests -v
```

Expected: **38 tests pass**. n8n itself is not required for these tests.

---

## The workbook

The loader accepts these columns, in any order and with flexible
capitalization/spacing:

| Column | Required | Example | Notes |
| --- | --- | --- | --- |
| `Staff Name` | Yes | `Ada Lovelace` | Used in the greeting. |
| `Staff ID` | Yes | `EMP-001` | Must be unique. |
| `Gender` | Yes | `Female` | Stored; not used to word the message. |
| `Email` | Yes | `ada@company.com` | Used to create the Teams chat. |
| `Department` | Yes | `Finance` | Included in the message. |

Completely blank rows are ignored. Invalid rows are skipped and reported with
their Excel row number; valid rows still proceed. The workbook must not have a
title row above the headers.

To use the existing command-line tool directly:

```powershell
python employee_service.py --file "C:\path\to\workbook.xlsx" --sheet "Sheet1"
```

Dry-run remains the default there; `--send` is required before it posts to an
n8n webhook. The n8n workflows in this repository do **not** use that webhook
path; they call the Python scripts locally.

---

## How it fits together

```text
16:00  Schedule Trigger
         └─ prepare_dispatch.py  (read + validate workbook)
              └─ local dispatch JSON
                   └─ Teams: create 1:1 chat
                        └─ Teams: send personalized message
                             └─ record_dispatch.py
                                  ├─ dispatch-log.jsonl
                                  └─ chat-map.json

08:35, 15:35, 16:35–19:35  Collect workflow
         └─ chat-map.json (today only)
              └─ Microsoft Graph: GET /chats/{id}/messages
                   └─ record_response.py
                        └─ responses.jsonl
```

The dispatch and collection workflows share **one delegated Microsoft Teams
OAuth2 credential**. App-only credentials cannot create chats or send normal
Teams chat messages, so the sending account must sign in.

Full setup, including the Entra app registration and the exact redirect URI, is
in [`docs/N8N_SETUP.md`](docs/N8N_SETUP.md).

---

## Local data files

Everything under `data/` is excluded from Git.

| File | Contents |
| --- | --- |
| `dispatch-latest.json` | Current run's employee records and personalized messages. |
| `dispatch-log.jsonl` | One record per send attempt (`sent` or `failed`). |
| `chat-map.json` | Chat ID → employee lookup for reply collection. |
| `responses.jsonl` | Employee replies, one record per Teams message, de-duplicated. |
| `errors.jsonl` | Sanitized n8n failures. Emails and token-like strings are redacted. |
| `logs/automation.log` | Rotating log; counts and errors, not message contents. |
| `incoming/` | Temporary files written by n8n and deleted after processing. |

Treat `data/` like the workbook: it contains names, emails, departments, and
employee replies. Agree a retention period with HR and delete old files.

---

## Safety rules built into the code

- **Dry-run is still the default** in `employee_service.py`.
- The new automation only writes files; it never calls Teams or Graph itself.
- Replies are accepted only from chat IDs in `chat-map.json`.
- The collector ignores the sender's own messages, system messages, empty
  messages, and messages older than the dispatch.
- `responses.jsonl` is de-duplicated by Teams message ID under a file lock, so
  overlapping collector runs cannot create duplicates.
- Logs do not include employee names, emails, or reply text.
- `errors.jsonl` redacts email addresses and token-like strings.
- The n8n dispatch workflow selects employees for logging by numeric index, not
  by interpolating workbook text into a shell command.
- Scripts use atomic writes and stale-lock recovery.

---

## Testing before going live

Do not activate the workflow against all employees immediately.

1. Make a one-row workbook for a test account you control.
2. Point a copy of the dispatch workflow at that workbook and `data/test/`.
3. Run it manually in n8n and confirm the Teams chat, greeting, date,
   department, and local dispatch log.
4. Reply from the test account and run the collect workflow manually.
5. Confirm the reply appears exactly once in `data/test/responses.jsonl`.
6. Run collection again and confirm no duplicate.
7. Confirm a message from the sending account is ignored.

The detailed checklist is section 9 of
[`docs/N8N_SETUP.md`](docs/N8N_SETUP.md).

---

## Limitations

- **Not tenant-tested.** See the status note at the top.
- **Self-hosted n8n is required.** The design uses the Execute Command node and
  local Python; n8n Cloud cannot run it.
- **n8n and Python must see the same folders.** If n8n runs in Docker, install
  the project inside the container or run n8n natively.
- **Teams Graph calls resolve employees by email.** The workbook has no Azure AD
  object IDs. If an email is ambiguous or missing in the tenant, that employee's
  dispatch fails and is recorded as `failed`.
- **Collection reads the newest 50 messages per chat.** That is ample for a
  1:1 check-in chat, but it is not an archive importer.
- **The old dashboard preview remains in `employee_service.py`** for local use,
  but is no longer being developed.

---

## Legacy `employee_service.py` options

`employee_service.py` is kept because the automation reuses its Excel loader,
validator, and message builder. It can still be used on its own:

| Option | Default | Meaning |
| --- | --- | --- |
| `--file PATH` | `staff.xlsx` | Workbook to read. |
| `--sheet NAME_OR_NUMBER` | first sheet | Which sheet to read. |
| `--send` | off | POST the JSON to `N8N_WEBHOOK_URL`. |
| `--dry-run` | on | Preview only. |
| `--preview-server` | off | Local preview at `http://127.0.0.1:8000/`. |
| `--port PORT` | `8000` | Preview port. |
| `--timeout SECONDS` | `20` | Webhook timeout. |
| `--preview-limit N` | `3` | Messages shown; `0` shows all. |
| `--init-template` | off | Create a header-only `staff.xlsx`. |
| `--force` | off | Allow `--init-template` to overwrite. |

Show the current list with:

```powershell
python employee_service.py --help
```
