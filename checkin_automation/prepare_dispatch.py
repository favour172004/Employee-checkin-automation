#!/usr/bin/env python3
"""Read the employee workbook and write a local dispatch file for n8n.

This is the only step that needs pandas/openpyxl. It writes a JSON file on
this computer; it never calls n8n, Teams, or Microsoft Graph.

Run it from the project folder (or call the script by its full path):

    python -m checkin_automation.prepare_dispatch --file "UPDATED LIST.xlsx"

Exit codes:
    0  a dispatch file was written with at least one employee
    1  no valid employees were found (or --fail-on-row-errors was used)
    2  the workbook or output file could not be used
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    # The reusable Excel code lives one level up, in employee_service.py.
    sys.path.insert(0, str(PROJECT_ROOT))

from employee_service import (  # noqa: E402  (path is adjusted above)
    Employee,
    EmployeeDataError,
    build_payload,
    load_employees,
)

from checkin_automation.logging_config import configure_logging  # noqa: E402
from checkin_automation.storage import StorageError, atomic_write_json  # noqa: E402

DEFAULT_FILE = "staff.xlsx"
DEFAULT_TIMEZONE = "Africa/Lagos"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_OUTPUT = DEFAULT_DATA_DIR / "dispatch-latest.json"


def resolve_now(timezone: str, now: datetime | None = None) -> datetime:
    """Return ``now`` in the requested timezone (default: the current time)."""
    try:
        zone = ZoneInfo(timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(
            f"Unknown timezone {timezone!r}. Use an IANA name such as "
            "'Africa/Lagos'."
        ) from exc

    if now is None:
        return datetime.now(zone)
    if now.tzinfo is None:
        return now.replace(tzinfo=zone)
    return now.astimezone(zone)


def _employee_record(employee: Employee) -> dict[str, str]:
    record = employee.to_dict()
    record["dispatch_status"] = "pending"
    return record


def build_dispatch(
    file_path: str | Path,
    sheet_name: str | int | None = None,
    now: datetime | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> dict[str, object]:
    """Build the dispatch object without writing anything.

    Raises:
        employee_service.EmployeeDataError: the workbook cannot be used.
        ValueError: the timezone name is invalid.
    """
    workbook = Path(file_path).expanduser()
    moment = resolve_now(timezone, now)
    result = load_employees(workbook, sheet_name=sheet_name, now=moment)
    payload = build_payload(result.employees, now=moment)

    employees = [_employee_record(employee) for employee in result.employees]
    return {
        "source": "checkin_automation.prepare_dispatch",
        "event": "daily_checkin",
        "status": "ready" if employees else "empty",
        "generated_at": payload["generated_at"],
        "checkin_date": payload["checkin_date"],
        "timezone": timezone,
        "workbook": str(workbook.resolve()),
        "sheet": sheet_name if sheet_name is not None else 0,
        "rows_read": result.rows_read,
        "blank_rows": result.blank_rows,
        "employee_count": len(employees),
        "row_error_count": len(result.errors),
        "errors": [asdict(error) for error in result.errors],
        "employees": employees,
    }


def write_dispatch(output_path: str | Path, dispatch: dict[str, object]) -> Path:
    """Atomically write the dispatch object and return the resolved path."""
    target = Path(output_path).expanduser()
    atomic_write_json(target, dispatch)
    return target.resolve()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Read the employee workbook and write a local JSON dispatch file. "
            "This step does not send anything to Teams or n8n."
        )
    )
    parser.add_argument(
        "--file",
        default=os.getenv("CHECKIN_WORKBOOK", DEFAULT_FILE),
        help=f"Excel workbook to read (default: {DEFAULT_FILE}).",
    )
    parser.add_argument(
        "--sheet",
        default=None,
        help="Sheet name or 1-based number (default: the first sheet).",
    )
    parser.add_argument(
        "--out",
        default=os.getenv("CHECKIN_DISPATCH_FILE", str(DEFAULT_OUTPUT)),
        help=f"Where to write the dispatch JSON (default: {DEFAULT_OUTPUT}).",
    )
    parser.add_argument(
        "--timezone",
        default=os.getenv("CHECKIN_TIMEZONE", DEFAULT_TIMEZONE),
        help=f"IANA timezone used for the date and greeting (default: {DEFAULT_TIMEZONE}).",
    )
    parser.add_argument(
        "--now",
        default=None,
        help="Override the current time (ISO 8601), useful for testing.",
    )
    parser.add_argument(
        "--log-dir",
        default=os.getenv("CHECKIN_LOG_DIR", str(DEFAULT_DATA_DIR / "logs")),
        help="Folder for automation.log (default: data/logs).",
    )
    parser.add_argument(
        "--fail-on-row-errors",
        action="store_true",
        help="Exit with code 1 when any worksheet row has a validation error.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logger = configure_logging("prepare_dispatch", log_dir=args.log_dir)

    sheet_name: str | int | None = args.sheet
    if isinstance(sheet_name, str) and sheet_name.isdigit():
        number = int(sheet_name)
        if number < 1:
            print("[ERROR] --sheet numbers start at 1.", file=sys.stderr)
            return 2
        sheet_name = number - 1

    moment = None
    if args.now:
        try:
            moment = datetime.fromisoformat(args.now)
        except ValueError:
            print(
                f"[ERROR] --now must be ISO 8601 (got {args.now!r}).",
                file=sys.stderr,
            )
            return 2

    try:
        dispatch = build_dispatch(
            args.file,
            sheet_name=sheet_name,
            now=moment,
            timezone=args.timezone,
        )
    except EmployeeDataError as exc:
        logger.error("Workbook rejected: %s", exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        logger.error("Configuration rejected: %s", exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    try:
        output = write_dispatch(args.out, dispatch)
    except StorageError as exc:
        logger.error("Could not write dispatch file: %s", exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    summary = {
        "status": dispatch["status"],
        "checkin_date": dispatch["checkin_date"],
        "employee_count": dispatch["employee_count"],
        "row_error_count": dispatch["row_error_count"],
        "output": str(output),
    }
    print("[prepare] " + json.dumps(summary, ensure_ascii=False))
    logger.info(
        "Prepared check-in for %s: %s employee(s), %s row error(s), file=%s",
        dispatch["checkin_date"],
        dispatch["employee_count"],
        dispatch["row_error_count"],
        output.name,
    )

    if not dispatch["employee_count"]:
        logger.error("No valid employees were found; nothing to dispatch.")
        return 1
    if args.fail_on_row_errors and dispatch["row_error_count"]:
        logger.error("Row errors present and --fail-on-row-errors was set.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
