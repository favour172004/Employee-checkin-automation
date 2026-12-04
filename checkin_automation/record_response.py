#!/usr/bin/env python3
"""Store employee Teams replies in a local JSON Lines file.

n8n writes the replies it fetched from Microsoft Graph to a small JSON file
and then calls this script. Only chats that appear in ``chat-map.json`` are
accepted, so unrelated Teams conversations can never be stored by mistake.

Expected input (one of these shapes):

* ``{"replies": [ ... ]}``
* a JSON array of reply objects
* a single reply object
* a raw Microsoft Graph chatMessage object

Each reply is de-duplicated by its Teams message ID.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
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
HTML_TAG_RE = re.compile(r"<[^>]+>")


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _parse_timestamp(value: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _text_without_html(value: str) -> str:
    return HTML_TAG_RE.sub(" ", value).replace("&nbsp;", " ").strip()


def _normalise_reply(raw: dict[str, Any]) -> dict[str, Any]:
    """Accept either our compact shape or a raw Graph chatMessage."""
    body = raw.get("body") if isinstance(raw.get("body"), dict) else {}
    sender = raw.get("from") if isinstance(raw.get("from"), dict) else {}
    user = sender.get("user") if isinstance(sender.get("user"), dict) else {}

    content = raw.get("content")
    if content is None:
        content = body.get("content", "")

    return {
        "chat_id": raw.get("chat_id") or raw.get("chatId") or "",
        "message_id": raw.get("message_id") or raw.get("id") or "",
        "sender_id": raw.get("sender_id") or user.get("id") or "",
        "created_at": raw.get("created_at") or raw.get("createdDateTime") or "",
        "content": str(content or ""),
        "content_type": raw.get("content_type") or body.get("contentType") or "text",
        "message_type": raw.get("message_type") or raw.get("messageType") or "message",
    }


def load_replies(path: str | Path) -> list[dict[str, Any]]:
    data = read_json_object(path, default=None)
    if data is None:
        raise StorageError(f"Reply file {path} is missing or empty.")

    if isinstance(data, dict) and isinstance(data.get("replies"), list):
        items = data["replies"]
    elif isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = [data]
    else:
        raise StorageError(
            f"Reply file {path} must contain an object, a list, or a 'replies' list."
        )

    return [item for item in items if isinstance(item, dict)]


def process_replies(
    replies: list[dict[str, Any]],
    *,
    chat_map: dict[str, Any],
    data_dir: str | Path = DEFAULT_DATA_DIR,
    dry_run: bool = False,
) -> dict[str, int]:
    """Match replies to employees and append new ones. Returns counters."""
    store = JsonlStore(Path(data_dir) / "responses.jsonl", id_field="response_id")
    existing = store.read()
    seen_ids = {
        str(record.get("response_id"))
        for record in existing
        if record.get("response_id")
    }
    counts = Counter(
        (str(record.get("staff_id")), str(record.get("checkin_date")))
        for record in existing
    )

    counters = {
        "received": len(replies),
        "stored": 0,
        "duplicates": 0,
        "own_messages": 0,
        "old_messages": 0,
        "system_messages": 0,
        "empty_messages": 0,
        "unmatched_chats": 0,
        "invalid": 0,
    }
    candidates: list[dict[str, Any]] = []

    for raw in replies:
        reply = _normalise_reply(raw)
        chat_id = str(reply["chat_id"]).strip()
        message_id = str(reply["message_id"]).strip()
        sender_id = str(reply["sender_id"]).strip()
        content = reply["content"]

        if not chat_id or not message_id or not sender_id:
            counters["invalid"] += 1
            continue
        if str(reply["message_type"]).lower() != "message":
            counters["system_messages"] += 1
            continue

        mapping = chat_map.get(chat_id)
        if not isinstance(mapping, dict):
            counters["unmatched_chats"] += 1
            continue
        if sender_id == str(mapping.get("sender_id") or ""):
            counters["own_messages"] += 1
            continue

        created = _parse_timestamp(str(reply["created_at"]))
        sent = _parse_timestamp(str(mapping.get("sent_at") or ""))
        if created and sent and created < sent:
            counters["old_messages"] += 1
            continue

        if not _text_without_html(content):
            counters["empty_messages"] += 1
            continue

        if message_id in seen_ids:
            counters["duplicates"] += 1
            continue

        staff_id = str(mapping.get("staff_id") or "")
        checkin_date = str(mapping.get("checkin_date") or "")
        key = (staff_id, checkin_date)
        counts[key] += 1
        seen_ids.add(message_id)

        candidate = {
            "response_id": message_id,
            "chat_id": chat_id,
            "message_id": message_id,
            "sender_id": sender_id,
            "staff_id": staff_id,
            "staff_name": mapping.get("staff_name", ""),
            "email": mapping.get("email", ""),
            "department": mapping.get("department", ""),
            "checkin_date": checkin_date,
            "created_at": reply["created_at"],
            "collected_at": _now_iso(),
            "content": content,
            "content_type": reply["content_type"],
            "sequence": counts[key],
            "source": "microsoft_teams",
        }
        candidates.append(candidate)
        counters["stored"] += 1

    if not dry_run and candidates:
        result = store.append(candidates)
        # A concurrent writer may have stored one of these IDs first.
        counters["stored"] = result.added_count
        counters["duplicates"] += result.duplicates
        counters["invalid"] += result.invalid

    return counters


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Store employee Teams replies in data/responses.jsonl."
    )
    parser.add_argument(
        "--file",
        required=True,
        help="JSON file written by n8n (a reply, a list, or {'replies': [...]}).",
    )
    parser.add_argument(
        "--data-dir",
        default=os.getenv("CHECKIN_DATA_DIR", str(DEFAULT_DATA_DIR)),
        help="Folder holding chat-map.json and responses.jsonl.",
    )
    parser.add_argument(
        "--chat-map",
        default="",
        help="Override the chat lookup file (default: <data-dir>/chat-map.json).",
    )
    parser.add_argument(
        "--log-dir",
        default=os.getenv("CHECKIN_LOG_DIR", str(DEFAULT_DATA_DIR / "logs")),
        help="Folder for automation.log.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Match and count replies without writing responses.jsonl.",
    )
    parser.add_argument(
        "--delete-file",
        action="store_true",
        help="Delete the input file after it has been processed successfully.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logger = configure_logging("record_response", log_dir=args.log_dir)
    data_dir = Path(args.data_dir)
    chat_map_path = Path(args.chat_map) if args.chat_map else data_dir / "chat-map.json"

    try:
        chat_map = read_json_object(chat_map_path, default={})
        if not isinstance(chat_map, dict):
            raise StorageError(f"{chat_map_path} must contain a JSON object.")
        replies = load_replies(args.file)
        counters = process_replies(
            replies,
            chat_map=chat_map,
            data_dir=data_dir,
            dry_run=args.dry_run,
        )
    except StorageError as exc:
        logger.error("Could not process replies: %s", exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    counters["dry_run"] = int(args.dry_run)
    print("[record_response] " + json.dumps(counters, ensure_ascii=False))
    logger.info(
        "Replies: received=%s stored=%s duplicates=%s own=%s old=%s "
        "unmatched=%s system=%s empty=%s invalid=%s dry_run=%s",
        counters["received"],
        counters["stored"],
        counters["duplicates"],
        counters["own_messages"],
        counters["old_messages"],
        counters["unmatched_chats"],
        counters["system_messages"],
        counters["empty_messages"],
        counters["invalid"],
        args.dry_run,
    )

    if args.delete_file and not args.dry_run:
        try:
            Path(args.file).unlink()
        except OSError as exc:
            logger.warning("Could not delete reply file %s: %s", args.file, exc)

    # Unmatched/old/own messages are normal (the workflow fetches whole chats),
    # so they are not treated as failures.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
