#!/usr/bin/env python3
"""Employee Daily Check-in Automation.

This script:
1. Reads employee details from an Excel workbook (staff.xlsx by default).
2. Checks that the workbook and each row contain the required information.
3. Builds a personalized daily check-in message for every employee.
4. Optionally sends all valid records as JSON to an n8n webhook.
5. Optionally serves a local-only browser preview with --preview-server.

Safety:
    * Dry-run is the DEFAULT. Nothing is sent unless you pass --send.
    * The webhook URL is read from the N8N_WEBHOOK_URL environment variable.
    * The browser preview binds to 127.0.0.1, masks emails, and never calls n8n.
    * No employee data is included in this project. Create staff.xlsx yourself.

Beginner tip:
    Run "python employee_service.py --help" to see all options.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pandas as pd
import requests
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# The exact column names we expect in the Excel file.
REQUIRED_COLUMNS: tuple[str, ...] = (
    "staff_name",
    "staff_id",
    "gender",
    "email",
    "department",
)

DEFAULT_FILE = "staff.xlsx"
WEBHOOK_ENV_VAR = "N8N_WEBHOOK_URL"
PREVIEW_HOST = "127.0.0.1"  # Local machine only - never 0.0.0.0.
DEFAULT_PREVIEW_PORT = 8000
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmployeeDataError(Exception):
    """The workbook cannot be used (for example, a column is missing)."""


class WebhookError(Exception):
    """The n8n webhook request failed."""


@dataclass
class Employee:
    """One validated employee record, ready to be sent to n8n."""

    staff_name: str
    staff_id: str
    gender: str
    email: str
    department: str
    checkin_date: str
    checkin_message: str

    def to_dict(self) -> dict[str, str]:
        """Convert the employee to a plain dictionary for JSON."""
        return {
            "staff_name": self.staff_name,
            "staff_id": self.staff_id,
            "gender": self.gender,
            "email": self.email,
            "department": self.department,
            "checkin_date": self.checkin_date,
            "checkin_message": self.checkin_message,
        }


@dataclass
class RowError:
    """A problem found in one Excel row."""

    excel_row: int
    staff_id: str
    reason: str


@dataclass
class LoadResult:
    """Everything produced by reading and validating the workbook."""

    employees: list[Employee]
    errors: list[RowError]
    rows_read: int
    blank_rows: int


def _clean(value: Any) -> str:
    """Turn an Excel cell into trimmed text, treating blanks as empty strings."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _clean_staff_id(value: Any) -> str:
    """Keep staff IDs stable; Excel sometimes turns 1001 into 1001.0."""
    text = _clean(value)
    if re.fullmatch(r"\d+\.0+", text):
        return text.split(".")[0]
    return text


def _normalize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Make column names forgiving: trim spaces, lowercase, use underscores."""
    dataframe = dataframe.copy()
    dataframe.columns = [
        re.sub(r"[\s\-]+", "_", str(column).replace("\ufeff", "").strip().lower())
        for column in dataframe.columns
    ]
    return dataframe


def load_employees(
    file_path: Path,
    sheet_name: str | int | None = None,
    now: datetime | None = None,
) -> LoadResult:
    """Read and validate the workbook, returning valid employees and row errors.

    Raises:
        EmployeeDataError: if the file is missing, cannot be read, or does not
            contain all required columns.
    """
    now = now or datetime.now()

    if not file_path.exists():
        raise EmployeeDataError(
            f"Workbook not found: {file_path}. "
            f"Create it with 'python employee_service.py --init-template' "
            f"or pass --file with the correct path."
        )

    try:
        selected_sheet = sheet_name if sheet_name is not None else 0
        dataframe = pd.read_excel(
            file_path,
            sheet_name=selected_sheet,
            dtype=str,            # Keep IDs and phone-like values as text.
            keep_default_na=False,  # Blank cells become "" instead of NaN.
            engine="openpyxl",
        )
    except ValueError as exc:
        raise EmployeeDataError(
            f"Could not read sheet {selected_sheet!r} from {file_path}: {exc}"
        ) from exc
    except Exception as exc:
        raise EmployeeDataError(
            f"Could not read {file_path}. Is it a valid .xlsx file? Details: {exc}"
        ) from exc

    if not isinstance(dataframe, pd.DataFrame):
        raise EmployeeDataError(
            "The workbook must contain a single table on the selected sheet."
        )

    dataframe = _normalize_columns(dataframe)

    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in dataframe.columns
    ]
    if missing_columns:
        raise EmployeeDataError(
            "Missing required column(s): "
            + ", ".join(missing_columns)
            + ". Expected columns: "
            + ", ".join(REQUIRED_COLUMNS)
            + "."
        )

    employees: list[Employee] = []
    errors: list[RowError] = []
    seen_staff_ids: set[str] = set()
    rows_read = 0
    blank_rows = 0

    for index, row in dataframe.iterrows():
        excel_row = int(index) + 2  # +2 because Excel starts at 1 and row 1 is headers.
        values = {column: _clean(row[column]) for column in REQUIRED_COLUMNS}
        values["staff_id"] = _clean_staff_id(row["staff_id"])

        # Skip rows that are completely empty (a common Excel artifact).
        if not any(values.values()):
            blank_rows += 1
            continue

        rows_read += 1
        problems: list[str] = []

        missing_fields = [
            column for column in REQUIRED_COLUMNS if not values[column]
        ]
        if missing_fields:
            problems.append("missing " + ", ".join(missing_fields))

        if values["email"] and not EMAIL_PATTERN.match(values["email"]):
            problems.append("invalid email address")

        if values["staff_id"] and values["staff_id"] in seen_staff_ids:
            problems.append("duplicate staff_id")

        if problems:
            errors.append(
                RowError(
                    excel_row=excel_row,
                    staff_id=values["staff_id"],
                    reason="; ".join(problems),
                )
            )
            continue

        seen_staff_ids.add(values["staff_id"])
        employees.append(
            Employee(
                staff_name=values["staff_name"],
                staff_id=values["staff_id"],
                gender=values["gender"],
                email=values["email"],
                department=values["department"],
                checkin_date=now.date().isoformat(),
                checkin_message=build_checkin_message(
                    staff_name=values["staff_name"],
                    department=values["department"],
                    now=now,
                ),
            )
        )

    return LoadResult(
        employees=employees,
        errors=errors,
        rows_read=rows_read,
        blank_rows=blank_rows,
    )


def build_checkin_message(
    staff_name: str,
    department: str,
    now: datetime | None = None,
) -> str:
    """Create a friendly, personalized check-in message.

    The greeting changes with the time of day. We deliberately do not use
    gender in the wording, so the message stays respectful for everyone.
    """
    now = now or datetime.now()

    if now.hour < 12:
        greeting = "Good morning"
    elif now.hour < 17:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    date_text = now.strftime("%A, %d %B %Y")

    return (
        f"{greeting}, {staff_name}!\n\n"
        f"Here is your daily check-in for {date_text}.\n"
        f"Department: {department}\n\n"
        "Please share:\n"
        "1. Your top priority for today\n"
        "2. Anything blocking your work\n\n"
        "Reply when you are done. Have a great day!"
    )


def build_payload(
    employees: list[Employee],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build the JSON object that will be POSTed to n8n."""
    now = now or datetime.now()
    return {
        "source": "employee_service",
        "event": "daily_checkin",
        "generated_at": now.isoformat(timespec="seconds"),
        "checkin_date": now.date().isoformat(),
        "employee_count": len(employees),
        "employees": [employee.to_dict() for employee in employees],
    }


def mask_email(email: str) -> str:
    """Hide most of an email address for safe console/browser previews."""
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    visible = local[:1] if local else ""
    return f"{visible}***@{domain}"


def mask_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Copy a payload with every email masked, for safe previews."""
    masked = dict(payload)
    masked["employees"] = [
        {**record, "email": mask_email(record["email"])}
        for record in payload["employees"]
    ]
    return masked


def send_to_n8n(
    payload: dict[str, Any],
    webhook_url: str,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """POST the payload to the n8n webhook and return basic response details.

    Raises:
        WebhookError: for a bad URL, timeout, connection problem, or HTTP error.
    """
    if not webhook_url.startswith(("http://", "https://")):
        raise WebhookError(
            f"{WEBHOOK_ENV_VAR} must start with http:// or https://."
        )

    try:
        response = requests.post(
            webhook_url,
            json=payload,
            timeout=timeout,
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
    except requests.Timeout as exc:
        raise WebhookError(f"Request timed out after {timeout:g} seconds.") from exc
    except requests.ConnectionError as exc:
        raise WebhookError(
            "Could not connect to the webhook. Check the URL and that n8n is running."
        ) from exc
    except requests.HTTPError as exc:
        body = (exc.response.text or "").strip()[:300] if exc.response else ""
        status = exc.response.status_code if exc.response else "unknown"
        message = f"n8n returned HTTP {status}."
        if body:
            message += f" Response: {body}"
        raise WebhookError(message) from exc
    except requests.RequestException as exc:
        raise WebhookError(f"Webhook request failed: {exc}") from exc

    return {
        "status_code": response.status_code,
        "response_preview": (response.text or "").strip()[:300],
    }


def describe_webhook(webhook_url: str) -> str:
    """Show only the scheme and host of the webhook so tokens stay private."""
    parts = urlsplit(webhook_url)
    host = parts.hostname or "unknown-host"
    if parts.port:
        host = f"{host}:{parts.port}"
    return f"{parts.scheme}://{host}/..."


def create_template(file_path: Path, force: bool = False) -> None:
    """Create an empty staff.xlsx with only the header row (no fake people)."""
    if file_path.exists() and not force:
        raise EmployeeDataError(
            f"{file_path} already exists. Use --force to overwrite it."
        )

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "staff"
    worksheet.append(list(REQUIRED_COLUMNS))

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in worksheet[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    widths = {
        "staff_name": 26,
        "staff_id": 16,
        "gender": 12,
        "email": 32,
        "department": 24,
    }
    for position, column in enumerate(REQUIRED_COLUMNS, start=1):
        worksheet.column_dimensions[get_column_letter(position)].width = widths[column]

    worksheet.freeze_panes = "A2"

    try:
        workbook.save(file_path)
    except OSError as exc:
        raise EmployeeDataError(
            f"Could not save {file_path}: {exc}"
        ) from exc


def _preview_message_limit(value: int) -> int | None:
    """0 or a negative number means 'show every message'."""
    return None if value <= 0 else value


def print_summary(
    file_path: Path,
    result: LoadResult,
    dry_run: bool,
    send_status: str | None = None,
) -> None:
    """Print an at-a-glance report of what happened."""
    print()
    print("=" * 64)
    print("Employee Daily Check-in Summary")
    print("=" * 64)
    print(f"Workbook            : {file_path.resolve()}")
    mode = "DRY RUN (no requests sent)" if dry_run else "LIVE (webhook called)"
    print(f"Mode                : {mode}")
    print(f"Rows with data      : {result.rows_read}")
    print(f"Employees processed : {len(result.employees)}")
    print(f"Rows with errors    : {len(result.errors)}")
    if result.blank_rows:
        print(f"Blank rows skipped  : {result.blank_rows}")
    if send_status:
        print(f"Webhook             : {send_status}")
    elif dry_run:
        print("Webhook             : not called (dry run)")

    if result.errors:
        print()
        print("Errors:")
        for error in result.errors:
            staff_id = error.staff_id or "no staff_id"
            print(f"  - Excel row {error.excel_row} ({staff_id}): {error.reason}")
    else:
        print()
        print("Errors              : none")

    print("=" * 64)


def _html(value: Any) -> str:
    """Escape text before placing it into HTML (prevents broken/malicious text)."""
    return escape(str(value), quote=True)


def _preview_page(style: str, body: str) -> str:
    """Wrap the preview body in a small standalone HTML page."""
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>Employee Daily Check-in Preview</title>"
        + style
        + "</head><body>"
        + body
        + "</body></html>"
    )


def build_preview_html(
    file_path: Path,
    sheet_name: str | int | None = None,
) -> str:
    """Render an HTML preview of the workbook, reading it fresh on each request."""
    style = """
<style>
  :root { color-scheme: light; }
  body {
    margin: 0 auto; padding: 28px 20px 60px; max-width: 1000px;
    font-family: "Segoe UI", Roboto, Arial, sans-serif;
    color: #1f2937; background: #f5f7fa; line-height: 1.5;
  }
  .top { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; }
  h1 { font-size: 1.8rem; margin: 0; color: #143a5c; }
  h2 { font-size: 1.2rem; margin: 0 0 12px; color: #143a5c; }
  h3 { margin: 0 0 6px; font-size: 1.05rem; color: #143a5c; }
  .badge {
    background: #d9f0e1; color: #14663a; border: 1px solid #8fd0a5;
    border-radius: 999px; padding: 6px 12px; font-size: .8rem; font-weight: 700;
  }
  .intro { color: #4b5563; }
  .panel, .card, .stat {
    background: #fff; border: 1px solid #dde3ea; border-radius: 10px;
    padding: 16px 18px; margin: 16px 0; box-shadow: 0 1px 2px rgba(0,0,0,.04);
  }
  .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
  .stat { margin: 0; }
  .stat .label { display: block; font-size: .78rem; text-transform: uppercase; color: #6b7280; }
  .stat strong { font-size: 1.25rem; word-break: break-all; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; }
  .card { margin: 0; }
  .meta { color: #6b7280; font-size: .9rem; margin: 4px 0; }
  pre {
    white-space: pre-wrap; word-break: break-word; background: #f3f5f8;
    border: 1px solid #e2e6ec; border-radius: 6px; padding: 12px;
    font-family: Consolas, "Courier New", monospace; font-size: .88rem;
  }
  .warn { border-left: 5px solid #e0a100; }
  .ok { border-left: 5px solid #2f9e5f; }
  .error { border-left: 5px solid #d64545; }
  code { background: #eceff3; border-radius: 4px; padding: 2px 5px; }
  footer { margin-top: 32px; color: #6b7280; font-size: .85rem; }
</style>
"""
    header = (
        "<div class='top'><h1>Employee Daily Check-in</h1>"
        "<span class='badge'>LOCAL PREVIEW - NOTHING SENT</span></div>"
    )

    try:
        result = load_employees(file_path, sheet_name=sheet_name)
    except EmployeeDataError as exc:
        body = (
            header
            + "<section class='panel error'><h2>Nothing to preview yet</h2>"
            + f"<pre>{_html(exc)}</pre>"
            + "<p>Create the workbook with:</p>"
            + "<pre>python employee_service.py --init-template</pre>"
            + "<p>Add one employee per row, then refresh this page.</p></section>"
        )
        return _preview_page(style, body)

    payload = build_payload(result.employees)
    masked_payload = mask_payload(payload)

    stats = [
        ("Workbook", str(file_path)),
        ("Rows with data", str(result.rows_read)),
        ("Employees processed", str(len(result.employees))),
        ("Rows with errors", str(len(result.errors))),
    ]
    if result.blank_rows:
        stats.append(("Blank rows skipped", str(result.blank_rows)))
    stats_html = "".join(
        f"<div class='stat'><span class='label'>{_html(label)}</span>"
        f"<strong>{_html(value)}</strong></div>"
        for label, value in stats
    )

    if result.errors:
        error_items = "".join(
            f"<li>Excel row {_html(error.excel_row)} "
            f"(staff_id: {_html(error.staff_id or 'none')}): "
            f"{_html(error.reason)}</li>"
            for error in result.errors
        )
        errors_html = (
            f"<section class='panel warn'><h2>Row errors ({len(result.errors)})</h2>"
            f"<ul>{error_items}</ul></section>"
        )
    else:
        errors_html = (
            "<section class='panel ok'><h2>Validation</h2>"
            "<p>No row errors found.</p></section>"
        )

    if result.employees:
        cards = "".join(
            "<article class='card'>"
            f"<h3>{_html(employee.staff_name)}</h3>"
            f"<p class='meta'>Staff ID: {_html(employee.staff_id)} &nbsp;|&nbsp; "
            f"Department: {_html(employee.department)}</p>"
            f"<p class='meta'>Email: {_html(mask_email(employee.email))} "
            "(masked in preview)</p>"
            f"<pre>{_html(employee.checkin_message)}</pre>"
            "</article>"
            for employee in result.employees
        )
        messages_html = (
            "<section><h2>Check-in messages</h2>"
            f"<div class='grid'>{cards}</div></section>"
        )
    else:
        messages_html = (
            "<section class='panel'><h2>Check-in messages</h2>"
            "<p>No valid employee rows found. Add your records to the workbook "
            "and refresh this page.</p></section>"
        )

    json_text = json.dumps(masked_payload, indent=2, ensure_ascii=False)
    body = (
        header
        + f"<p class='intro'>This page reads <code>{_html(file_path.resolve())}</code> "
        "from your computer every time you refresh. It never calls n8n.</p>"
        + f"<section class='stats'>{stats_html}</section>"
        + errors_html
        + messages_html
        + "<section><h2>JSON that n8n would receive</h2>"
        + "<p class='meta'>Emails are masked here. No request has been sent.</p>"
        + f"<pre>{_html(json_text)}</pre></section>"
        + "<footer>Refresh after editing staff.xlsx. Press Ctrl+C in the "
        "terminal to stop the server.</footer>"
    )
    return _preview_page(style, body)


class PreviewHandler(BaseHTTPRequestHandler):
    """Serve the local preview page on every browser refresh."""

    file_path: Path = Path(DEFAULT_FILE)
    sheet_name: str | int | None = None

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if path not in ("/", "/index.html"):
            self.send_error(404, "Not Found")
            return

        data = build_preview_html(self.file_path, self.sheet_name).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; "
            "base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[preview] {fmt % args}")


def run_preview_server(
    file_path: Path,
    sheet_name: str | int | None = None,
    port: int = DEFAULT_PREVIEW_PORT,
) -> None:
    """Start a browser preview bound to this computer only."""
    if not 1 <= port <= 65535:
        raise EmployeeDataError(
            f"--port must be between 1 and 65535 (got {port})."
        )

    handler = type(
        "ConfiguredPreviewHandler",
        (PreviewHandler,),
        {"file_path": file_path, "sheet_name": sheet_name},
    )

    try:
        server = ThreadingHTTPServer((PREVIEW_HOST, port), handler)
    except OSError as exc:
        raise EmployeeDataError(
            f"Could not start the preview at http://{PREVIEW_HOST}:{port}/: {exc}"
        ) from exc

    print(f"[OK] Local preview running at http://{PREVIEW_HOST}:{port}/")
    print("     Visible on this computer only. No n8n requests are made.")
    print("     Press Ctrl+C to stop the server.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPreview server stopped.")
    finally:
        server.server_close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Define the command-line options."""
    parser = argparse.ArgumentParser(
        description=(
            "Read staff.xlsx, build daily check-in messages, and optionally "
            "send the records to an n8n webhook. Dry-run is the default."
        )
    )
    parser.add_argument(
        "--file",
        default=DEFAULT_FILE,
        help=f"Path to the Excel workbook (default: {DEFAULT_FILE}).",
    )
    parser.add_argument(
        "--sheet",
        default=None,
        help="Sheet name or 1-based number to read (default: the first sheet).",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="Actually POST the records to n8n. Without this flag, nothing is sent.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview only (this is already the default; useful for clarity).",
    )
    parser.add_argument(
        "--preview-server",
        action="store_true",
        help="Start a local-only browser preview at http://127.0.0.1:8000/.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PREVIEW_PORT,
        help=f"Port for --preview-server (default: {DEFAULT_PREVIEW_PORT}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="Webhook timeout in seconds (default: 20).",
    )
    parser.add_argument(
        "--preview-limit",
        type=int,
        default=3,
        help="How many messages to show in dry-run mode. Use 0 for all (default: 3).",
    )
    parser.add_argument(
        "--init-template",
        action="store_true",
        help="Create an empty workbook with the required header row, then exit.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow --init-template to overwrite an existing workbook.",
    )
    args = parser.parse_args(argv)

    if args.send and args.dry_run:
        parser.error("--send and --dry-run cannot be used together.")
    if args.preview_server and args.send:
        parser.error("--preview-server and --send cannot be used together.")

    return args


def main(argv: list[str] | None = None) -> int:
    """Run the program and return an exit code (0 = success)."""
    args = parse_args(argv)
    file_path = Path(args.file).expanduser()

    if args.init_template:
        try:
            create_template(file_path, force=args.force)
        except EmployeeDataError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2
        print(f"[OK] Created an empty template: {file_path.resolve()}")
        print("Add one employee per row, then run:")
        print(f"  python employee_service.py --file \"{file_path}\"")
        return 0

    dry_run = not args.send
    webhook_url = os.getenv(WEBHOOK_ENV_VAR, "").strip()

    if not dry_run and not webhook_url:
        print(
            f"[ERROR] {WEBHOOK_ENV_VAR} is not set. "
            f"Set it before using --send, or run in dry-run mode.",
            file=sys.stderr,
        )
        return 2

    sheet_name: str | int | None = args.sheet
    if isinstance(sheet_name, str) and sheet_name.isdigit():
        sheet_number = int(sheet_name)
        if sheet_number < 1:
            print(
                "[ERROR] --sheet numbers start at 1 (1 = first sheet).",
                file=sys.stderr,
            )
            return 2
        sheet_name = sheet_number - 1

    if args.preview_server:
        try:
            run_preview_server(file_path, sheet_name=sheet_name, port=args.port)
        except EmployeeDataError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2
        return 0

    try:
        result = load_employees(file_path, sheet_name=sheet_name)
    except EmployeeDataError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    if not result.employees:
        print_summary(file_path, result, dry_run=dry_run)
        if result.errors:
            print("\nNo valid employees could be processed.")
        else:
            print(
                "\nNo employee rows found. Use --init-template to create the workbook, "
                "then add your employees."
            )
        return 1 if result.errors else 0

    payload = build_payload(result.employees)

    if dry_run:
        limit = _preview_message_limit(args.preview_limit)
        preview = result.employees if limit is None else result.employees[:limit]

        print()
        print("Check-in message preview")
        print("-" * 64)
        for employee in preview:
            print(f"\n[{employee.staff_name} | {employee.staff_id} | {employee.department}]")
            print(employee.checkin_message)
        remaining = len(result.employees) - len(preview)
        if remaining > 0:
            print(f"\n... {remaining} more message(s) not shown.")
            print("Use --preview-limit 0 to show all messages.")

        masked_preview = mask_payload(payload)
        masked_preview["employees"] = masked_preview["employees"][:1]
        print()
        print("JSON payload shape (first employee, email masked)")
        print("-" * 64)
        print(json.dumps(masked_preview, indent=2, ensure_ascii=False))
        print_summary(file_path, result, dry_run=True)
        print("\nNothing was sent. Re-run with --send when you are ready.")
        return 1 if result.errors else 0

    send_status: str | None = None
    send_failed = False
    try:
        response = send_to_n8n(payload, webhook_url, timeout=args.timeout)
        send_status = (
            f"POST succeeded (HTTP {response['status_code']}) to "
            f"{describe_webhook(webhook_url)}"
        )
        print(f"[OK] Sent {len(result.employees)} employee record(s) to n8n.")
    except WebhookError as exc:
        send_status = f"POST failed: {exc}"
        send_failed = True
        print(f"[ERROR] {exc}", file=sys.stderr)

    print_summary(file_path, result, dry_run=False, send_status=send_status)

    if result.errors:
        print(
            "\nSome rows were skipped because of the errors above. "
            "Fix those rows and run again if needed."
        )

    return 1 if (result.errors or send_failed) else 0


if __name__ == "__main__":
    raise SystemExit(main())
