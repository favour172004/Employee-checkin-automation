#!/usr/bin/env python3
"""Record the result of one Teams dispatch (called by n8n after sending).

The check-in message is sent by n8n's Microsoft Teams node. This script only
writes local bookkeeping:

* ``dispatch-log.jsonl`` - one line per attempt (sent or failed)
* ``chat-map.json``      - chat ID to employee lookup used to collect replies

It uses only the Python standard library, so n8n can call it once per employee
without paying the pandas import cost.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from checkin_automation.logging_config import configure_logging  # noqa: E402
from checkin_automation.storage import (  # noqa: E402
    JsonlStore,
    StorageError,
    read_json_object,
    redact_text,
    update_json,
)

DEFAULT_DATA_DIR = PROJECT_ROOT / "data"


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _clean(value: Any) -> str:
    return str(value or "").strip()


def load_dispatch(path: str | Path) -> dict[str, Any]:
    data = read_json_object(path, default=None)
    if not isinstance(data, dict):
        raise StorageError(
            f"Dispatch file {path} is missing or does not contain a JSON object. "
            "Run prepare_dispatch.py first."
        )
    return data


def find_employee(
    dispatch: dict[str, Any],
    staff_id: str = "",
    index: int | None = None,
) -> dict[str, Any]:
    """Find an employee by Staff ID, or by position in the dispatch file.

    n8n uses ``index`` so an unusual Staff ID from the workbook is never
    interpolated into a shell command.
    """
    employees = dispatch.get("employees", [])
    if not isinstance(employees, list):
        raise StorageError("The dispatch file has no employee list.")

    if index is not None:
        if index < 0 or index >= len(employees):
            raise StorageError(
                f"Employee index {index} is outside the dispatch list "
                f"(0-{len(employees) - 1})."
            )
        employee = employees[index]
        if not isinstance(employee, dict):
            raise StorageError(f"Employee index {index} is not an object.")
        return employee

    wanted = _clean(staff_id)
    for employee in employees:
        if isinstance(employee, dict) and _clean(employee.get("staff_id")) == wanted:
            return employee
    raise StorageError(
        f"Staff ID {wanted!r} is not in the dispatch file. "
        "The workbook may have changed since the messages were sent."
    )


def _chat_map_entry(
    employee: dict[str, Any],
    *,
    chat_id: str,
    message_id: str,
    sender_id: str,
    sent_at: str,
    checkin_date: str,
) -> dict[str, str]:
    return {
        "staff_id": _clean(employee.get("staff_id")),
        "staff_name": _clean(employee.get("staff_name")),
        "email": _clean(employee.get("email")),
        "department": _clean(employee.get("department")),
        "checkin_date": checkin_date,
        "chat_id": chat_id,
        "message_id": message_id,
        "sender_id": sender_id,
        "sent_at": sent_at,
    }


def record(
    *,
    staff_id: str = "",
    index: int | None = None,
    status: str = "sent",
    checkin_date: str = "",
    chat_id: str = "",
    message_id: str = "",
    sender_id: str = "",
    sent_at: str = "",
    error_code: str = "",
    dispatch_file: str | Path,
    data_dir: str | Path = DEFAULT_DATA_DIR,
) -> dict[str, Any]:
    """Write one dispatch record and update the chat lookup table."""
    status = status.lower().strip()
    if status not in {"sent", "failed"}:
        raise ValueError("status must be 'sent' or 'failed'")

    dispatch = load_dispatch(dispatch_file)
    employee = find_employee(dispatch, staff_id, index)
    staff_id = _clean(employee.get("staff_id"))
    data_path = Path(data_dir)
    recorded_at = _now_iso()
    checkin_date = _clean(checkin_date) or _clean(dispatch.get("checkin_date"))

    if status == "sent":
        chat_id = _clean(chat_id)
        message_id = _clean(message_id)
        sender_id = _clean(sender_id)
        missing = [
            name
            for name, value in (
                ("chat_id", chat_id),
                ("message_id", message_id),
                ("sender_id", sender_id),
            )
            if not value
        ]
        if missing:
            raise ValueError(
                "A sent record needs " + ", ".join(missing) + ". "
                "Check the n8n Teams node output."
            )
        record_id = message_id
        sent_at = _clean(sent_at) or recorded_at
    else:
        record_id = f"{checkin_date}:{staff_id}:failed:{recorded_at}"
        sent_at = _clean(sent_at) or recorded_at

    entry: dict[str, Any] = {
        "record_id": record_id,
        "status": status,
        "staff_id": _clean(staff_id),
        "checkin_date": checkin_date,
        "staff_name": _clean(employee.get("staff_name")),
        "email": _clean(employee.get("email")),
        "department": _clean(employee.get("department")),
        "chat_id": _clean(chat_id),
        "message_id": _clean(message_id),
        "sender_id": _clean(sender_id),
        "sent_at": sent_at,
        "recorded_at": recorded_at,
    }
    if status == "failed":
        entry["error_code"] = redact_text(error_code or "unknown", limit=120)

    store = JsonlStore(data_path / "dispatch-log.jsonl", id_field="record_id")
    result = store.append([entry])

    if status == "sent":
        update_json(
            data_path / "chat-map.json",
            lambda current: {
                **(current if isinstance(current, dict) else {}),
                entry["chat_id"]: _chat_map_entry(
                    employee,
                    chat_id=entry["chat_id"],
                    message_id=entry["message_id"],
                    sender_id=entry["sender_id"],
                    sent_at=entry["sent_at"],
                    checkin_date=entry["checkin_date"],
                ),
            },
            default={},
        )

    return {
        "status": status,
        "staff_id": entry["staff_id"],
        "recorded": result.added_count == 1,
        "duplicate": result.duplicates > 0,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Record a Teams dispatch result in local JSON files."
    )
    who = parser.add_mutually_exclusive_group(required=True)
    who.add_argument("--staff-id", default="", help="Staff ID from the workbook.")
    who.add_argument(
        "--index",
        type=int,
        default=None,
        help="Zero-based position in the dispatch file (safer for n8n).",
    )
    parser.add_argument(
        "--status",
        default="sent",
        choices=("sent", "failed"),
        help="Whether the Teams send succeeded (default: sent).",
    )
    parser.add_argument("--date", default="", help="Check-in date (YYYY-MM-DD).")
    parser.add_argument("--chat-id", default="", help="Teams chat ID (sent only).")
    parser.add_argument("--message-id", default="", help="Teams message ID (sent only).")
    parser.add_argument(
        "--sender-id",
        default="",
        help="Microsoft Graph user ID of the signed-in sender (sent only).",
    )
    parser.add_argument(
        "--sent-at",
        default="",
        help="Message createdDateTime from Teams (sent only).",
    )
    parser.add_argument(
        "--error-code",
        default="",
        help="Short error code for a failed attempt (no employee data).",
    )
    parser.add_argument(
        "--dispatch-file",
        default=os.getenv(
            "CHECKIN_DISPATCH_FILE", str(DEFAULT_DATA_DIR / "dispatch-latest.json")
        ),
        help="Dispatch JSON produced by prepare_dispatch.py.",
    )
    parser.add_argument(
        "--data-dir",
        default=os.getenv("CHECKIN_DATA_DIR", str(DEFAULT_DATA_DIR)),
        help="Folder for dispatch-log.jsonl and chat-map.json.",
    )
    parser.add_argument(
        "--log-dir",
        default=os.getenv("CHECKIN_LOG_DIR", str(DEFAULT_DATA_DIR / "logs")),
        help="Folder for automation.log.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logger = configure_logging("record_dispatch", log_dir=args.log_dir)

    try:
        summary = record(
            staff_id=args.staff_id,
            index=args.index,
            status=args.status,
            checkin_date=args.date,
            chat_id=args.chat_id,
            message_id=args.message_id,
            sender_id=args.sender_id,
            sent_at=args.sent_at,
            error_code=args.error_code,
            dispatch_file=args.dispatch_file,
            data_dir=args.data_dir,
        )
    except (StorageError, ValueError) as exc:
        logger.error("Could not record dispatch: %s", exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print("[record_dispatch] " + json.dumps(summary, ensure_ascii=False))
    logger.info(
        "Dispatch %s for staff_id=%s (recorded=%s, duplicate=%s)",
        summary["status"],
        summary["staff_id"],
        summary["recorded"],
        summary["duplicate"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
