# Wiring plan: Work Intelligence platform

What has to be connected to turn the dashboard design into the working system
in the process-flow diagram (sections 1–10). Status as of 2026-12-04.

**Built:** dashboard UI (`dashboard/`, synthetic data), Excel loader and
validator (`employee_service.py`), local storage helpers (`checkin_automation/`).
**Not built:** everything below marked ☐.

---

## 1. The target shape

```text
                    ┌──────────────────────── Microsoft 365 tenant ───────────────────────┐
 08:45 Mon–Fri      │  Teams bot (Azure Bot Service)                                       │
 scheduler ───────► │   • proactive 1:1 message to each employee not on leave              │
                    │   • Adaptive Card with the 5 check-in questions + Submit             │
                    │   • reminder cards Fri/Sat for timesheets                            │
                    └───────────────┬──────────────────────────────────────▲──────────────┘
                                    │ card submit (HTTPS POST)              │ proactive send
                                    ▼                                       │
                    ┌──────────────────────────── Backend API (Python) ─────┴──────────────┐
                    │  /api/messages   ← Bot Framework endpoint                            │
                    │  /api/...        ← dashboard REST endpoints                          │
                    │  enrichment job  → NVIDIA API (build.nvidia.com): tag project,        │
                    │                    extract blockers, skills, themes                   │
                    │  rules: Saturday 23:59 lock, exceptions, 4-stage approvals            │
                    └───────────────┬──────────────────────────────────────────────────────┘
                                    │ SQL
                                    ▼
                              Database (PostgreSQL; SQLite for local dev)
                                    ▲
                                    │ REST (JSON), Entra ID sign-in
                              Dashboard (dashboard/, React)
```

The current n8n design (4 PM plain-text message, then polling chats for
replies) is replaced by the bot. A bot gives the interactive card the client
asked for, returns structured answers (no free-text parsing), and does not
need to read anyone's chat history.

---

## 2. Teams: who does what

The client asked whether the Teams check-in is built on our side or theirs.
It is split:

| Task | Who | Notes |
| --- | --- | --- |
| Bot code: cards, scheduling, saving answers | **Us** | Python, Bot Framework SDK, in this repo |
| Adaptive Card design (5 questions) | **Us** | Mirrors the dashboard form |
| Teams app manifest (`manifest.json` + icons, zipped) | **Us** | We produce the zip |
| Entra ID app registration for the bot | **Client IT** | Needs a tenant admin |
| Azure Bot resource, linked to that app, Teams channel on | **Client IT** | Needs an Azure subscription; free tier is enough |
| Upload / approve the Teams app in Teams Admin Center, pre-install for all staff | **Client IT** | Pre-install is required: a bot can only message someone first if the app is installed for them |
| Public HTTPS URL for `/api/messages` | **Shared** | We deploy; they approve where it is hosted |
| Graph permission to read leave/out-of-office (if used) | **Client IT** | Admin consent |

Simpler fallback if IT cannot set up a bot: **Power Automate** "Post adaptive
card in a chat and wait for a response", one flow run per employee, posting
answers to our API. It needs no Azure Bot, but has flow-run limits and is
harder to version. Recommended only if the bot route is blocked.

☐ Confirm the send time: the diagram says **8:45 AM**; the client message says
**8 AM**. The code will read it from config (`CHECKIN_TIME`).

---

## 3. AI enrichment (NVIDIA)

Section 3 of the flow ("tag and match projects, identify keywords, skills,
blockers and themes") uses an LLM through the NVIDIA API catalog
(build.nvidia.com). That API is OpenAI-compatible:

- base URL `https://integrate.api.nvidia.com/v1`, `POST /chat/completions`
- key from build.nvidia.com (`nvapi-…`), stored only in `.env` as
  `NVIDIA_API_KEY`; never committed, never sent to the browser
- model chosen in config (`NVIDIA_MODEL`), e.g. a Llama 3.x instruct model

Per check-in the backend sends the plan + blocker text with the employee's
project list, and asks for strict JSON:

```json
{ "project": "Heirs Insurance — Claims Portal", "confidence": 0.82,
  "activities": ["Claims API pagination"], "skills": ["API design"],
  "blocker": { "present": true, "theme": "Environment / access" } }
```

Rules: names and emails are **not** sent to the model, only the free text and
project names; low-confidence matches are left for the employee to confirm in
the timesheet; if the API is down the check-in is still saved and enriched
later.

☐ Waiting on: the NVIDIA API key (the user will provide it).

---

## 4. Screen-by-screen wiring

Every number on the dashboard today comes from `dashboard/src/data/mock.ts`.
Each row is one replacement.

| Screen / element | Endpoint (☐ to build) | Source |
| --- | --- | --- |
| Sign-in, role (Employee / Manager / PMO·COO) | `GET /api/me` | Entra ID token → employee row → role |
| **Overview · PMO/COO** stat tiles | `GET /api/metrics/summary?date=` | check-ins, timesheets, approvals |
| Approval pipeline counts, oldest wait | `GET /api/approvals/pipeline` | approvals table |
| Check-in response rate (16 weekdays) | `GET /api/metrics/response-rate?days=16` | dispatch log vs check-ins, minus leave |
| Utilization by function | `GET /api/metrics/utilization?week=` | timesheet hours ÷ available hours per department |
| Planned vs actual capacity | `GET /api/metrics/capacity?weeks=6` | plans (check-ins/projects) vs approved hours |
| Blocker themes | `GET /api/blockers/themes?date=` | AI-tagged blockers |
| Projects table | `GET /api/projects` | project taxonomy + logged hours |
| **Overview · Manager** approvals list, Approve / Return | `GET /api/approvals?approver=me`, `POST /api/approvals/{id}/approve`, `POST /api/approvals/{id}/return` | approvals |
| Team blockers, team check-ins | `GET /api/checkins?team=me&date=` | check-ins where supervisor = me |
| **Overview · Employee** check-in form | `POST /api/checkins` (same handler as the Teams card) | — |
| Hours this week, by project, 6-week history | `GET /api/timesheets/me?week=` | timesheet entries |
| **Check-ins** list, filters, detail panel | `GET /api/checkins?date=&department=&q=&filter=` | check-ins + employees |
| Awaiting reply | `GET /api/checkins/pending?date=` | expected (not on leave) − responded |
| **Timesheets** grid (pre-filled) | `GET /api/timesheets/me?week=`, `PUT /api/timesheets/me` | entries seeded from check-ins |
| Submit / withdraw | `POST /api/timesheets/{id}/submit`, `/withdraw` | timesheet status |
| Request to reopen past week | `POST /api/timesheets/{id}/exceptions` | exceptions (needs approval, logged) |
| **Approvals** queue, stage filter, bulk approve | `GET /api/approvals?stage=`, `POST /api/approvals/bulk-approve` | approvals |
| Export button | `GET /api/reports/export?week=` (CSV) | all of the above |

---

## 5. Data model (☐)

| Table | Key fields |
| --- | --- |
| `employees` | staff_id, name, email, department, supervisor_email, role, active |
| `leave` | staff_id, start_date, end_date, source |
| `projects` | id, name, kind (External/Internal), project_manager_email, department |
| `checkin_dispatches` | id, staff_id, date, sent_at, channel, status |
| `checkins` | id, staff_id, date, mood, plan, aware, blocker, outside, submitted_at |
| `checkin_tags` | checkin_id, project_id, confidence, activities, skills, blocker_theme |
| `timesheets` | id, staff_id, week_start, status (draft/submitted/in_review/approved/returned/locked) |
| `timesheet_entries` | timesheet_id, project_id, activity, date, hours, from_checkin |
| `approvals` | id, timesheet_id, stage (pm/functional/pmo/coo), approver_email, decision, comment, decided_at |
| `exceptions` | id, timesheet_id, reason, requested_by, approved_by, status |
| `audit_log` | actor, action, entity, entity_id, at, before, after |

Dates are ISO `YYYY-MM-DD`; times are stored UTC and shown in Africa/Lagos.

---

## 6. Business rules to implement (☐)

1. **Daily trigger** (Mon–Fri, `CHECKIN_TIME`): skip employees on leave; send
   the card to everyone else; record each dispatch.
2. **Timesheet** pre-filled from the week's check-ins; editable until
   **Saturday 23:59 Africa/Lagos**, then locked. Reminders Friday and Saturday.
3. **Exceptions**: reopening a locked week needs approval; every exception is
   logged.
4. **Approvals**: external project → project manager; internal project →
   functional manager (the workbook supervisor); PM-logged time → Head of PMO;
   COO approves in batch. Each stage can return with a comment.
5. **Committed** data is locked and feeds reports; an audit trail is kept.

---

## 7. Integrations still unknown (☐ ask the client)

| Diagram item | Question |
| --- | --- |
| HR / leave system | Which system, and does it have an API or export? Until then: a leave sheet or Outlook out-of-office via Graph. |
| Project taxonomy | Jira, Azure DevOps or a spreadsheet? Who owns the list? |
| Project managers | Where is "who is PM of which project" recorded? |
| Head of PMO / COO | Names/emails for the last two approval stages. |
| BI (Power BI, Tableau) | Is a CSV export enough, or a direct database view? |
| Hosting | Azure (simplest next to the bot) or on-prem? |

---

## 8. Staff workbook findings (`UPDATED LIST001.xlsx`)

Checked 2026-12-04, counts only, nothing copied into the repo:

- 125 employees, 28 departments, 7 columns: Staff ID, Staff Name, Gender,
  Email, Supervisor, supervisor email, Department. All employee emails valid.
- **Supervisor email column needs cleaning:** in 106 of 125 rows the cell has
  the supervisor's name in front of the address. The loader can extract the
  address, but HR should fix the source.
- 19 rows have no Supervisor name.
- None of the 35 supervisors appear in the staff list, so managers need their
  own rows (or a separate managers sheet) to sign in and approve.
- The existing loader (`employee_service.py`) still loads this file (it
  only checks its 5 required columns) but silently drops the two supervisor
  columns; it must be extended to keep them for approval routing.

---

## 9. Build order

1. ☐ Backend skeleton: FastAPI, database models, import from the workbook
   (with supervisor columns), `GET /api/me`, seed data.
2. ☐ Check-in API + dashboard check-in screens on real data.
3. ☐ Teams bot: Adaptive Card, proactive send, card submit → `POST /api/checkins`.
   Tested in a dev tenant or with one test user before anyone else.
4. ☐ NVIDIA enrichment job (needs the key).
5. ☐ Timesheets: pre-fill, edit, submit, Saturday lock, exceptions.
6. ☐ Approvals: routing, 4 stages, bulk approve, audit log.
7. ☐ Metrics endpoints → Overview dashboards; CSV export.
8. ☐ Entra ID sign-in for the dashboard; role-based access.
9. ☐ Leave and project-taxonomy integrations once the client confirms sources.
