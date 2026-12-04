#!/usr/bin/env python3
"""Append a sanitized n8n workflow error to ``data/errors.jsonl``.

The n8n Error Trigger workflow writes its error object to a temporary JSON
file and calls this script. Personal data and token-like strings are removed
before anything is stored or logged.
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
)

DEFAULT_DATA_DIR = PROJECT_ROOT / "data"


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def build_error_record(data: dict[str, Any]) -> dict[str, Any]:
    execution = data.get("execution") if isinstance(data.get("execution"), dict) else {}
    workflow = data.get("workflow") if isinstance(data.get("workflow"), dict) else {}
    error = execution.get("error") if isinstance(execution.get("error"), dict) else {}

    execution_id = str(execution.get("id") or data.get("execution_id") or "")
    node = str(
        execution.get("lastNodeExecuted")
        or data.get("last_node")
        or data.get("node")
        or "unknown"
    )
    occurred_at = str(data.get("occurred_at") or _now_iso())
    message = redact_text(
        error.get("message") or data.get("error_message") or "unknown error",
        limit=500,
    )
    workflow_name = str(workflow.get("name") or data.get("workflow_name") or "unknown")

    return {
        "error_id": f"{execution_id or 'manual'}:{node}:{occurred_at}",
        "occurred_at": occurred_at,
        "workflow": workflow_name,
        "execution_id": execution_id,
        "last_node": node,
        "message": message,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Store a sanitized n8n error in data/errors.jsonl."
    )
    parser.add_argument("--file", required=True, help="JSON file written by n8n.")
    parser.add_argument(
        "--data-dir",
        default=os.getenv("CHECKIN_DATA_DIR", str(DEFAULT_DATA_DIR)),
        help="Folder for errors.jsonl.",
    )
    parser.add_argument(
        "--log-dir",
        default=os.getenv("CHECKIN_LOG_DIR", str(DEFAULT_DATA_DIR / "logs")),
        help="Folder for automation.log.",
    )
    parser.add_argument(
        "--delete-file",
        action="store_true",
        help="Delete the input file after it has been stored.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logger = configure_logging("record_error", log_dir=args.log_dir)

    try:
        data = read_json_object(args.file, default=None)
        if not isinstance(data, dict):
            raise StorageError(f"Error file {args.file} must contain a JSON object.")
        record = build_error_record(data)
        store = JsonlStore(Path(args.data_dir) / "errors.jsonl", id_field="error_id")
        result = store.append([record])
    except StorageError as exc:
        logger.error("Could not store workflow error: %s", exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(
        "[record_error] "
        + json.dumps(
            {
                "workflow": record["workflow"],
                "execution_id": record["execution_id"],
                "recorded": result.added_count == 1,
            },
            ensure_ascii=False,
        )
    )
    logger.error(
        "Workflow failure stored: workflow=%s execution=%s node=%s message=%s",
        record["workflow"],
        record["execution_id"],
        record["last_node"],
        record["message"],
    )

    if args.delete_file:
        try:
            Path(args.file).unlink()
        except OSError as exc:
            logger.warning("Could not delete error file %s: %s", args.file, exc)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
