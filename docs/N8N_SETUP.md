# Daily check-in with n8n and Microsoft Teams

This is the setup guide for the automation that runs every weekday at **4:00 PM
(Africa/Lagos)**. It reads the employee workbook on this computer, sends one
personalized Teams chat message per employee, and stores replies in a local
JSON Lines file.

> **Status: not yet validated against a Microsoft 365 tenant.**
> The Python data and storage layer is tested locally (see
> [What has been tested](#what-has-been-tested)). The Teams send and reply
> collection steps are implemented but **must be tested with a test account**
> before they are used for real employees. Nothing here has sent a real
> message.

---

## 1. How it fits together

```
Windows / Linux host
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│  n8n (self-hosted)                                               │
│  ┌─────────────────────┐        ┌──────────────────────────────┐ │
│  │ Dispatch workflow   │        │ Collect-replies workflow     │ │
│  │ 16:00 Mon-Fri       │        │ 08:35, 15:35, 16:35-19:35    │ │
│  └─────────┬───────────┘        └──────────────┬───────────────┘ │
│            │ Execute Command                   │ HTTP Request     │
│            ▼                                   ▼                  │
│  ┌─────────────────────┐        ┌──────────────────────────────┐ │
│  │ prepare_dispatch.py │        │ Microsoft Graph              │ │
│  │ reads staff.xlsx    │        │ GET /chats/{id}/messages     │ │
│  └─────────┬───────────┘        └──────────────┬───────────────┘ │
│            │ local JSON                        │ local JSON       │
│            ▼                                   ▼                  │
│  ┌─────────────────────┐        ┌──────────────────────────────┐ │
│  │ Microsoft Teams     │        │ record_response.py           │ │
│  │ node: create chat   │        │ data/responses.jsonl         │ │
│  │ node: send message  │        └──────────────────────────────┘ │
│  └─────────┬───────────┘                                         │
│            │ local JSON                                          │
│            ▼                                                     │
│  ┌─────────────────────┐                                         │
│  │ record_dispatch.py  │                                         │
│  │ chat-map.json       │                                         │
│  └─────────────────────┘                                         │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

Three n8n workflows are provided in `n8n/`:

| File | Purpose |
| --- | --- |
| `daily-checkin-dispatch.json` | Schedule 4 PM, prepare data, create a 1:1 chat, send the check-in, record the result. |
| `daily-checkin-collect.json` | Check only the known check-in chats for new employee replies and store them. |
| `error-handler.json` | Error Trigger workflow that writes a sanitized failure to `data/errors.jsonl`. |

**One credential is used for all Microsoft Graph work:** the n8n
**Microsoft Teams OAuth2 API** credential. Both HTTP Request nodes
(**Get sender ID** and **Get chat messages**) reuse the same credential, so you
do not need a second app registration or token store.

**Deployment requirement:** the n8n **Execute Command** node only exists on
self-hosted n8n. n8n Cloud cannot run this Python code. n8n must be able to see
the same folders as Python (or Python must be installed inside the n8n
container).

---

## 2. What has been tested

Run locally and passing:

* `python -m unittest discover -s tests -v` — **38 tests** covering workbook
  validation, dispatch file creation, JSON Lines de-duplication, file locking,
  atomic writes, chat-map updates, reply matching, error redaction, and the
  structure of the three n8n workflow files.
* `prepare_dispatch.py` against the real `UPDATED LIST.xlsx` — **126 employees,
  0 row errors, check-in date 2026-12-03**.
* A simulated end-to-end run: prepare → record dispatch → store a reply →
  reject the sender's own message and an old message.
* The workflow JavaScript (employee expansion, today/previous-batch chat
  filter, reply filter, error sanitizer) was executed under Node with mocked
  n8n inputs.

Not tested yet (needs a Microsoft 365 tenant and a signed-in Teams account):

* Teams 1:1 chat creation.
* Teams message delivery.
* Reading messages back from Teams.
* n8n workflow execution (n8n is not installed on this computer).

Do not describe the automation as "working" until the steps in
[Test with one account](#9-test-with-one-account-first) pass.

---

## 3. Prerequisites

1. **Python 3.10+** with this project's virtual environment.
2. **n8n self-hosted**, version that includes the Microsoft Teams v2 nodes
   (the workflows use node type version `2`).
3. **A Microsoft 365 account** that will send the messages. It must be able to
   start 1:1 chats with the employees.
4. **An Entra app registration** for n8n's OAuth2 credential (section 5).
5. The employee workbook. The current live file is:
   `C:\Users\FavourKemele\Downloads\UPDATED LIST.xlsx`
   It is **not** copied into this project. Keep it wherever HR controls it.

---

## 4. Prepare the Python side

From the project folder:

```powershell
cd C:\Users\FavourKemele\employee-checkin
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create the local state files once:

```powershell
python -m checkin_automation.init_state
```

Expected output:

```text
[init_state] {"data_dir": "...\\employee-checkin\\data", "dispatch-log.jsonl": "created", ...}
```

Run the data stage without sending anything:

```powershell
python -m checkin_automation.prepare_dispatch `
  --file "C:\Users\FavourKemele\Downloads\UPDATED LIST.xlsx" `
  --out "C:\Users\FavourKemele\employee-checkin\data\dispatch-latest.json" `
  --timezone Africa/Lagos
```

Expected line:

```text
[prepare] {"status": "ready", "checkin_date": "2026-12-03", "employee_count": 126, "row_error_count": 0, ...}
```

This writes `data/dispatch-latest.json`. Open it only on a trusted computer: it
contains names, staff IDs, emails, departments, and the personalized messages.

---

## 5. Create the Entra app registration

1. Open **Microsoft Entra admin center** → **App registrations** → **New
   registration**.
2. Name it something clear, for example `Heirs Daily Check-in (n8n)`.
3. Supported account type: **Accounts in this organizational directory only**.
4. Redirect URI: **Web** →
   `https://<your-n8n-host>/rest/oauth2-credential/callback`
   (use the exact URL shown by n8n when you create the credential).
5. Create a **client secret** and copy the value and the **Application
   (client) ID**. You will paste them into n8n, not into this project.
6. Open **API permissions** → **Add a permission** → **Microsoft Graph** →
   **Delegated permissions** and add:

   | Permission | Why |
   | --- | --- |
   | `openid` | Sign-in identity. |
   | `offline_access` | Lets n8n refresh the token. |
   | `User.Read` | The dispatch workflow calls `GET /me` once to learn the sender's user ID. |
   | `User.Read.All` | Resolve an employee email to a Graph user ID when creating the chat. |
   | `Chat.ReadWrite` | Create a 1:1 chat, send a message, read replies. |

   `Group.ReadWrite.All` is in n8n's default Teams scope set but is not needed
   by these two workflows. You can keep the n8n defaults or use **Custom
   Scopes** with the smaller list above. If you keep the defaults, an admin must
   consent to `User.Read.All` and `Group.ReadWrite.All`.
7. Click **Grant admin consent** if your organization requires it.
8. In n8n: **Credentials** → **New** → **Microsoft Teams OAuth2 API**. Paste the
   client ID and secret, save, then click **Connect my account** and sign in
   with the account that will send the messages.

The sending account must be a real user (a delegated flow). App-only
credentials cannot create chats or send normal chat messages.

---

## 6. Import the workflows

In n8n: **Workflows** → **Import from File**, and import all three JSON files
from `n8n/`.

### 6.1 Replace the paths

The workflow files use the current Windows locations. If n8n runs on Linux, in
Docker, or in a different folder, update every path in:

* `Prepare dispatch data` (the command)
* `Read dispatch file` (file selector)
* `Record dispatch` and `Record failure` (commands)
* `Ensure state files`, `Read chat map`, `Write replies file`, `Store replies`
* `Write error file`, `Store error`

Use **forward slashes** in the n8n file nodes, for example
`/data/employee-checkin/data/dispatch-latest.json`. Execute Command strings can
use the native shell syntax of the n8n host.

The Python executable is
`C:/Users/FavourKemele/employee-checkin/.venv/Scripts/python.exe` on Windows.
On Linux it is usually
`/data/employee-checkin/.venv/bin/python`.

> If n8n runs in Docker, either install Python and this project inside the same
> container, or run n8n natively on the host. A container cannot see the host's
> `.venv` by default.

### 6.2 Select the credential

Open each Microsoft Teams node and both HTTP Request nodes (**Get sender ID**
and **Get chat messages**) and select the **Microsoft Teams OAuth2 API**
credential you created.

The HTTP Request nodes are already set to:

* Authentication: **Predefined Credential Type**
* Credential Type: **Microsoft Teams OAuth2 API**

### 6.3 Check the schedules

Both workflows use the timezone **Africa/Lagos** in **Workflow Settings**.

| Workflow | Cron | Meaning |
| --- | --- | --- |
| Dispatch | `0 0 16 * * 1-5` | 16:00, Monday-Friday. |
| Collect replies | `0 35 8,15-19 * * 1-5` | 08:35, 15:35, 16:35, 17:35, 18:35, 19:35, Monday-Friday. |

Adjust the cron expressions if your working week or timezone differs.

### 6.4 Set the error workflow

Open the **Dispatch** and **Collect replies** workflows → **Settings** →
**Error Workflow** → select **Daily Check-in - Error Handler**. Repeat for the
error handler itself if you want its own failures recorded.

---

## 7. What each workflow does

### Dispatch workflow

1. **Schedule 4 PM** starts the run.
2. **Prepare dispatch data** runs `prepare_dispatch.py`. It fails the workflow
   if the workbook cannot be read or has no valid rows.
3. **Read dispatch file** and **Parse dispatch JSON** load the local JSON.
4. **Has employees?** stops cleanly when the list is empty.
5. **Get sender ID** calls `GET /v1.0/me?$select=id` once. This ID is stored
   with each chat so the collector can ignore the sender's own messages.
6. **Expand employees** turns the `employees` array into one n8n item per
   person and adds a numeric `employee_index`.
7. **Loop Over Items** sends one message at a time (keeps Graph throttling
   predictable).
8. **Create 1:1 chat** uses the employee's email as the participant. Microsoft
   Graph returns the existing chat if one already exists.
9. **Send check-in message** sends the personalized `checkin_message` as plain
   text. The n8n promotional footer is disabled.
10. **Record dispatch** writes the chat ID, message ID, sender ID, and employee
    identity to local files. It selects the employee by `--index`, not by name
    or Staff ID, so workbook text is never pasted into a shell command.
    **Record failure** writes a failed attempt instead.
11. Both result paths return to the loop. The **done** output finishes at
    **Dispatch complete**.

### Collect-replies workflow

1. **Ensure state files** creates missing local files.
2. **Read chat map** loads the chats created by the dispatch workflow.
3. **Expand chats** keeps chats whose `checkin_date` is **today** in the
   workflow timezone. Before 4 PM there is no batch for today yet, so it also
   scans the most recent earlier batch. That catches replies sent after the
   previous evening's final check without scanning every stale chat.
4. **Get chat messages** calls
   `GET /v1.0/chats/{id}/messages?$top=50` with the same Teams credential.
   A failure is tolerated so one deleted chat cannot stop the rest.
5. **Filter employee replies** keeps real messages from the employee, ignores
   the sender's own messages, ignores messages older than the check-in, and
   ignores system messages.
6. **Convert replies to file** and **Write replies file** write a temporary
   JSON file.
7. **Store replies** calls `record_response.py`, which matches the chat to the
   employee and appends new replies to `data/responses.jsonl`. The temporary
   file is deleted.

Only chats in `data/chat-map.json` from today (plus the previous batch before
4 PM) are read. Re-reading is safe because replies are de-duplicated by Teams
message ID. The workflow does not subscribe to all tenant chats, which keeps
the permission scope and privacy impact smaller.

---

## 8. Local data files

All of these live under `data/`, which is in `.gitignore`.

| File | Contents |
| --- | --- |
| `dispatch-latest.json` | The current run's employee records and personalized messages. |
| `dispatch-log.jsonl` | One line per send attempt (sent or failed), with employee identity and Teams IDs. |
| `chat-map.json` | Chat ID → employee lookup used for replies. |
| `responses.jsonl` | Employee replies, one JSON object per message, de-duplicated by Teams message ID. |
| `errors.jsonl` | Sanitized n8n failures. Emails and token-like strings are redacted. |
| `logs/automation.log` | Rotating application log. Counts only, no message contents. |
| `incoming/` | Temporary files written by n8n and deleted after processing. |

Protect `data/` like the workbook itself. It contains personal data and
employee replies. Decide on a retention period with HR and delete old files on
a schedule.

---

## 9. Test with one account first

Do **not** activate the workflows against all 126 employees straight away.

1. Create a small test workbook with **one test account** you control. Use the
   same five columns (`Staff ID`, `Staff Name`, `Gender`, `Email`,
   `Department`).
2. Point a copy of the dispatch workflow at the test workbook and at a separate
   data folder, for example `data/test/`.
3. Run the workflow manually.
4. Confirm:
   - the Teams chat appears;
   - the message has the right greeting, date, and department;
   - no n8n promotional footer is appended;
   - `data/test/dispatch-log.jsonl` has a `sent` record;
   - `data/test/chat-map.json` contains the chat.
5. Reply in Teams from the test account.
6. Run the collect workflow manually.
7. Confirm `data/test/responses.jsonl` contains the reply exactly once.
8. Run the collect workflow again. Confirm the reply is **not** duplicated.
9. Reply from the sending account. Confirm it is ignored.
10. Only after all of that passes, switch the real workflow to the real workbook
    and first activate it for a small pilot group.

If any Teams step fails, fix it before activating. The workflow is deliberately
inactive after import.

---

## 10. Troubleshooting

**`No file(s) found` in Read dispatch file**
The path is wrong or n8n cannot see the folder. Use forward slashes and an
absolute path. If n8n is in Docker, the path inside the container is different
from the Windows path.

**`Cannot find module 'checkin_automation'`**
The workflow calls the script by its full path, which adds the project folder to
Python's import path. If you changed the command, keep the full path to
`checkin_automation/prepare_dispatch.py` (or run with the project folder as the
working directory).

**`The command "python" is not recognized`**
Use the full path to the virtual environment Python:
`.venv/Scripts/python.exe` on Windows, `.venv/bin/python` on Linux.

**`Forbidden` / `403` from Microsoft Graph**
The signed-in account is missing a delegated scope, or admin consent was not
granted. Re-check `User.Read`, `User.Read.All`, and `Chat.ReadWrite`, then
reconnect the credential. A 403 from `GET /me` usually means `User.Read` is
missing; a 403 when creating the chat usually means `Chat.ReadWrite` or
`User.Read.All` is missing.

**`Resource not found for the segment 'chats'`**
The chat ID was URL-encoded twice or is stale. The collect workflow encodes it
once with `encodeURIComponent`. Re-run the dispatch to refresh `chat-map.json`.

**The chat is created but the message is not sent**
Check that the Teams credential is selected on **both** Teams nodes, and that
the first node actually returned an `id`. The error branch writes a failed
attempt to `dispatch-log.jsonl`; the n8n execution view shows the Graph error.

**No replies are stored**
Confirm the employee replied in the same 1:1 chat. The collector reads only
chats in `chat-map.json`. Check `[record_response]` output in the n8n execution:
`unmatched_chats`, `old_messages`, and `own_messages` explain most misses.

**Duplicate replies**
`responses.jsonl` is de-duplicated by Teams message ID under a file lock. If you
see duplicates, check that every collector run uses the same `--data-dir` and
that the file has not been copied or merged by hand.

**The workflow runs at the wrong time**
Set **Workflow Settings → Timezone** to `Africa/Lagos` and keep the `--timezone`
argument on `prepare_dispatch` the same. The cron expression is evaluated in the
workflow timezone.

**`Execute Command` is missing**
You are on n8n Cloud. This design needs self-hosted n8n because Python and the
employee workbook stay on your machine.

---

## 11. Privacy and safety checklist

- [ ] I have written authorization to send check-in messages to employees in
      Teams.
- [ ] The sending account is a dedicated or approved account.
- [ ] The Entra app uses delegated permissions only and the client secret is
      stored in n8n, not in this repository.
- [ ] `data/` and the workbook are excluded from Git (already in `.gitignore`).
- [ ] I tested with one account and checked the message, the log, and the reply.
- [ ] I know how to deactivate the workflows.
- [ ] HR has agreed a retention period for `responses.jsonl`.
- [ ] I will not activate the full run until the test in section 9 passes.
