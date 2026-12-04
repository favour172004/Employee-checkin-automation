from __future__ import annotations

import io
import contextlib
import json
import tempfile
import unittest
from pathlib import Path

from checkin_automation.logging_config import reset_logging
from checkin_automation.record_response import (
    load_replies,
    main,
    process_replies,
)

CHAT_ID = "19:chat@thread.v2"


class RecordResponseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.chat_map = {
            CHAT_ID: {
                "staff_id": "EMP-001",
                "staff_name": "Ada Lovelace",
                "email": "ada@example.com",
                "department": "Finance",
                "checkin_date": "2026-12-03",
                "sent_at": "2026-12-03T15:00:00Z",
                "sender_id": "sender-1",
                "message_id": "message-1",
            }
        }

    def tearDown(self) -> None:
        reset_logging()
        self.temp.cleanup()

    def reply(
        self,
        message_id: str,
        *,
        chat_id: str = CHAT_ID,
        sender_id: str = "employee-1",
        created_at: str = "2026-12-03T15:05:00Z",
        content: str = "Priority: ship the report",
        message_type: str = "message",
    ) -> dict:
        return {
            "chat_id": chat_id,
            "message_id": message_id,
            "sender_id": sender_id,
            "created_at": created_at,
            "content": content,
            "message_type": message_type,
        }

    def test_filters_unrelated_messages_and_stores_a_reply(self) -> None:
        replies = [
            self.reply("m2"),
            self.reply("m3", sender_id="sender-1"),
            self.reply("m4", created_at="2026-12-03T14:00:00Z"),
            self.reply("m5", chat_id="19:other@thread.v2"),
            self.reply("m6", message_type="systemEventMessage"),
            self.reply("m7", content="<div><br></div>"),
            self.reply("", content="no id"),
        ]

        counters = process_replies(replies, chat_map=self.chat_map, data_dir=self.root)

        self.assertEqual(counters["stored"], 1)
        self.assertEqual(counters["own_messages"], 1)
        self.assertEqual(counters["old_messages"], 1)
        self.assertEqual(counters["unmatched_chats"], 1)
        self.assertEqual(counters["system_messages"], 1)
        self.assertEqual(counters["empty_messages"], 1)
        self.assertEqual(counters["invalid"], 1)

        stored = [
            json.loads(line)
            for line in (self.root / "responses.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["response_id"], "m2")
        self.assertEqual(stored[0]["staff_id"], "EMP-001")
        self.assertEqual(stored[0]["sequence"], 1)
        self.assertEqual(stored[0]["content"], "Priority: ship the report")

    def test_sequence_and_deduplication(self) -> None:
        process_replies([self.reply("m2")], chat_map=self.chat_map, data_dir=self.root)
        second = process_replies(
            [self.reply("m2"), self.reply("m3", created_at="2026-12-03T15:06:00Z")],
            chat_map=self.chat_map,
            data_dir=self.root,
        )
        self.assertEqual(second["stored"], 1)
        self.assertEqual(second["duplicates"], 1)

        stored = [
            json.loads(line)
            for line in (self.root / "responses.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual([record["sequence"] for record in stored], [1, 2])

    def test_dry_run_does_not_write(self) -> None:
        counters = process_replies(
            [self.reply("m2")],
            chat_map=self.chat_map,
            data_dir=self.root,
            dry_run=True,
        )
        self.assertEqual(counters["stored"], 1)
        self.assertFalse((self.root / "responses.jsonl").exists())

    def test_load_replies_accepts_wrapped_list(self) -> None:
        path = self.root / "replies.json"
        path.write_text(json.dumps({"replies": [self.reply("m2")]}), encoding="utf-8")
        self.assertEqual(len(load_replies(path)), 1)

    def test_cli_stores_and_deletes_input(self) -> None:
        reply_file = self.root / "incoming.json"
        reply_file.write_text(json.dumps({"replies": [self.reply("m2")]}), encoding="utf-8")
        (self.root / "chat-map.json").write_text(json.dumps(self.chat_map), encoding="utf-8")

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(
                [
                    "--file",
                    str(reply_file),
                    "--data-dir",
                    str(self.root),
                    "--log-dir",
                    str(self.root / "logs"),
                    "--delete-file",
                ]
            )

        self.assertEqual(code, 0)
        self.assertFalse(reply_file.exists())
        self.assertTrue((self.root / "responses.jsonl").exists())
        self.assertIn("[record_response]", stdout.getvalue())

    def test_cli_missing_file_returns_one(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(
                [
                    "--file",
                    str(self.root / "missing.json"),
                    "--data-dir",
                    str(self.root),
                    "--log-dir",
                    str(self.root / "logs"),
                ]
            )
        self.assertEqual(code, 1)

    def test_raw_graph_message_shape_is_accepted(self) -> None:
        raw = {
            "id": "graph-message-1",
            "chatId": CHAT_ID,
            "createdDateTime": "2026-12-03T15:05:00Z",
            "messageType": "message",
            "from": {"user": {"id": "employee-1"}},
            "body": {"content": "Blocked on approval", "contentType": "text"},
        }
        counters = process_replies([raw], chat_map=self.chat_map, data_dir=self.root)
        self.assertEqual(counters["stored"], 1)


if __name__ == "__main__":
    unittest.main()
