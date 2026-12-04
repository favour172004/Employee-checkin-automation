from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path

from checkin_automation.storage import (
    JsonlStore,
    StorageError,
    atomic_write_json,
    file_lock,
    read_json_object,
    redact_text,
    update_json,
)


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_append_deduplicates_by_id(self) -> None:
        store = JsonlStore(self.root / "items.jsonl", id_field="id")
        first = store.append([{"id": "a", "value": 1}, {"id": "b", "value": 2}])
        self.assertEqual(first.added_count, 2)

        second = store.append([{"id": "b", "value": 99}, {"id": "c", "value": 3}])
        self.assertEqual(second.added_count, 1)
        self.assertEqual(second.duplicates, 1)

        records = store.read()
        self.assertEqual([record["id"] for record in records], ["a", "b", "c"])
        self.assertEqual(records[1]["value"], 2)

    def test_missing_id_is_invalid(self) -> None:
        store = JsonlStore(self.root / "items.jsonl", id_field="id")
        result = store.append([{"value": 1}, {"id": "", "value": 2}])
        self.assertEqual(result.added_count, 0)
        self.assertEqual(result.invalid, 2)

    def test_corrupt_lines_are_skipped(self) -> None:
        path = self.root / "items.jsonl"
        path.write_text(
            '{"id": "a"}\nnot-json\n\n{"id": "b"}\n',
            encoding="utf-8",
        )
        store = JsonlStore(path, id_field="id")
        self.assertEqual([record["id"] for record in store.read()], ["a", "b"])

    def test_utf8_bom_is_tolerated(self) -> None:
        json_path = self.root / "bom.json"
        json_path.write_text('\ufeff{"a": 1}', encoding="utf-8")
        self.assertEqual(read_json_object(json_path), {"a": 1})

        lines_path = self.root / "bom.jsonl"
        lines_path.write_text('\ufeff{"id": "a"}\n', encoding="utf-8")
        store = JsonlStore(lines_path, id_field="id")
        self.assertEqual(store.read(), [{"id": "a"}])

    def test_atomic_json_round_trip(self) -> None:
        path = self.root / "nested" / "state.json"
        atomic_write_json(path, {"hello": "world"})
        self.assertEqual(read_json_object(path), {"hello": "world"})
        self.assertEqual(list(path.parent.glob("*.tmp-*")), [])

    def test_update_json_is_serialised(self) -> None:
        path = self.root / "map.json"
        update_json(path, lambda current: {**(current or {}), "first": 1}, default={})
        update_json(path, lambda current: {**(current or {}), "second": 2}, default={})
        self.assertEqual(read_json_object(path), {"first": 1, "second": 2})

    def test_lock_timeout(self) -> None:
        lock = self.root / "busy.lock"
        lock.write_text("held", encoding="utf-8")
        try:
            with self.assertRaises(StorageError):
                with file_lock(lock, timeout=0.1):
                    pass
        finally:
            lock.unlink(missing_ok=True)

    def test_concurrent_appends_keep_every_record(self) -> None:
        store = JsonlStore(self.root / "items.jsonl", id_field="id")

        def worker(start: int) -> None:
            for number in range(10):
                store.append([{"id": f"{start}-{number}"}])

        threads = [threading.Thread(target=worker, args=(index,)) for index in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        records = store.read()
        self.assertEqual(len(records), 80)
        self.assertEqual(len({record["id"] for record in records}), 80)

    def test_redaction(self) -> None:
        text = redact_text("Failed for ada@example.com token " + "x" * 40)
        self.assertNotIn("ada@example.com", text)
        self.assertNotIn("x" * 40, text)


if __name__ == "__main__":
    unittest.main()
