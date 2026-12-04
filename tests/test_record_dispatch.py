from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from checkin_automation.record_dispatch import record
from checkin_automation.storage import StorageError


class RecordDispatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.dispatch_file = self.root / "dispatch-latest.json"
        self.dispatch_file.write_text(
            json.dumps(
                {
                    "checkin_date": "2026-12-03",
                    "employees": [
                        {
                            "staff_id": "EMP-001",
                            "staff_name": "Ada Lovelace",
                            "email": "ada@example.com",
                            "department": "Finance",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _record(self, **overrides):
        arguments = {
            "staff_id": "EMP-001",
            "status": "sent",
            "checkin_date": "2026-12-03",
            "chat_id": "19:chat@thread.v2",
            "message_id": "message-1",
            "sender_id": "sender-1",
            "sent_at": "2026-12-03T15:00:00Z",
            "dispatch_file": self.dispatch_file,
            "data_dir": self.root,
        }
        arguments.update(overrides)
        return record(**arguments)

    def test_sent_record_updates_log_and_chat_map(self) -> None:
        summary = self._record()
        self.assertTrue(summary["recorded"])

        log = [
            json.loads(line)
            for line in (self.root / "dispatch-log.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0]["status"], "sent")
        self.assertEqual(log[0]["staff_id"], "EMP-001")

        chat_map = json.loads((self.root / "chat-map.json").read_text(encoding="utf-8"))
        self.assertIn("19:chat@thread.v2", chat_map)
        self.assertEqual(chat_map["19:chat@thread.v2"]["email"], "ada@example.com")
        self.assertEqual(chat_map["19:chat@thread.v2"]["sender_id"], "sender-1")

    def test_same_message_is_idempotent(self) -> None:
        self.assertTrue(self._record()["recorded"])
        second = self._record()
        self.assertFalse(second["recorded"])
        self.assertTrue(second["duplicate"])

        log = (self.root / "dispatch-log.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(log), 1)

    def test_failed_record_does_not_create_chat_mapping(self) -> None:
        summary = self._record(
            status="failed",
            chat_id="",
            message_id="",
            sender_id="",
            error_code="chat_create_failed",
        )
        self.assertTrue(summary["recorded"])
        self.assertFalse((self.root / "chat-map.json").exists())

        log = [
            json.loads(line)
            for line in (self.root / "dispatch-log.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(log[0]["status"], "failed")
        self.assertEqual(log[0]["error_code"], "chat_create_failed")

    def test_sent_requires_teams_ids(self) -> None:
        with self.assertRaises(ValueError):
            self._record(chat_id="")

    def test_unknown_staff_id_is_rejected(self) -> None:
        with self.assertRaises(StorageError):
            self._record(staff_id="EMP-999")

    def test_employee_can_be_selected_by_index(self) -> None:
        summary = self._record(staff_id="", index=0)
        self.assertEqual(summary["staff_id"], "EMP-001")
        with self.assertRaises(StorageError):
            self._record(staff_id="", index=99)

    def test_missing_dispatch_file_is_rejected(self) -> None:
        with self.assertRaises(StorageError):
            self._record(dispatch_file=self.root / "missing.json")


if __name__ == "__main__":
    unittest.main()
