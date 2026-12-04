#!/usr/bin/env python3
"""Create the local data files the n8n workflows expect.

Run this once after installing, and at the start of the reply-collection
workflow. It never overwrites existing data.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from checkin_automation.storage import StorageError, atomic_write_json  # noqa: E402

DEFAULT_DATA_DIR = PROJECT_ROOT / "data"


def ensure_state(data_dir: str | Path = DEFAULT_DATA_DIR) -> dict[str, str]:
    root = Path(data_dir)
    (root / "incoming").mkdir(parents=True, exist_ok=True)
    (root / "logs").mkdir(parents=True, exist_ok=True)

    chat_map = root / "chat-map.json"
    if not chat_map.exists():
        atomic_write_json(chat_map, {})

    created: dict[str, str] = {"data_dir": str(root.resolve())}
    for name in ("dispatch-log.jsonl", "responses.jsonl", "errors.jsonl"):
        path = root / name
        if not path.exists():
            path.touch()
            created[name] = "created"
        else:
            created[name] = "present"
    created["chat-map.json"] = "present" if chat_map.exists() else "created"
    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create local check-in data files.")
    parser.add_argument(
        "--data-dir",
        default=os.getenv("CHECKIN_DATA_DIR", str(DEFAULT_DATA_DIR)),
        help="Folder for local state (default: data).",
    )
    args = parser.parse_args(argv)

    try:
        summary = ensure_state(args.data_dir)
    except (StorageError, OSError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    print("[init_state] " + json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
