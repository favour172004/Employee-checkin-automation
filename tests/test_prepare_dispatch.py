from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from openpyxl import Workbook

from checkin_automation.logging_config import reset_logging
from checkin_automation.prepare_dispatch import (
    build_dispatch,
    main,
    resolve_now,
    write_dispatch,
)
from employee_service import EmployeeDataError

HEADERS = ["Staff ID", "Staff Name", "Gender", "Email", "Department"]


def make_workbook(path: Path, rows: list[list[str]], headers: list[str] | None = None) -> Path:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sheet1"
    sheet.append(headers or HEADERS)
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


class PrepareDispatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.workbook = make_workbook(
            self.root / "staff.xlsx",
            [
                ["EMP-001", "Ada Lovelace", "Female", "ada@example.com", "Finance"],
                ["EMP-002", "Grace Hopper", "Female", "grace@example.com", "Operations"],
            ],
        )

    def tearDown(self) -> None:
        reset_logging()
        self.temp.cleanup()

    def test_builds_one_record_per_valid_employee(self) -> None:
        moment = datetime(2026, 12, 3, 16, 0, tzinfo=ZoneInfo("Africa/Lagos"))
        dispatch = build_dispatch(self.workbook, now=moment, timezone="Africa/Lagos")

        self.assertEqual(dispatch["status"], "ready")
        self.assertEqual(dispatch["employee_count"], 2)
        self.assertEqual(dispatch["row_error_count"], 0)
        self.assertEqual(dispatch["checkin_date"], "2026-12-03")
        self.assertEqual(dispatch["employees"][0]["staff_name"], "Ada Lovelace")
        self.assertIn("Good afternoon, Ada Lovelace!", dispatch["employees"][0]["checkin_message"])
        self.assertIn("Department: Finance", dispatch["employees"][0]["checkin_message"])
        self.assertEqual(dispatch["employees"][0]["dispatch_status"], "pending")
        self.assertEqual(dispatch["errors"], [])

    def test_invalid_rows_are_reported_but_valid_rows_survive(self) -> None:
        workbook = make_workbook(
            self.root / "mixed.xlsx",
            [
                ["EMP-001", "Ada", "Female", "ada@example.com", "Finance"],
                ["EMP-002", "Grace", "Female", "not-an-email", "Operations"],
                ["EMP-001", "Duplicate", "Male", "dup@example.com", "Sales"],
            ],
        )
        moment = datetime(2026, 12, 3, 9, 0, tzinfo=ZoneInfo("Africa/Lagos"))
        dispatch = build_dispatch(workbook, now=moment, timezone="Africa/Lagos")

        self.assertEqual(dispatch["employee_count"], 1)
        self.assertEqual(dispatch["row_error_count"], 2)
        reasons = " ".join(error["reason"] for error in dispatch["errors"])
        self.assertIn("invalid email", reasons)
        self.assertIn("duplicate staff_id", reasons)

    def test_missing_column_is_fatal(self) -> None:
        workbook = make_workbook(
            self.root / "missing.xlsx",
            [["EMP-001", "Ada", "Female", "Finance"]],
            headers=["Staff ID", "Staff Name", "Gender", "Department"],
        )
        with self.assertRaises(EmployeeDataError):
            build_dispatch(workbook)

    def test_write_dispatch_creates_parent_folder(self) -> None:
        dispatch = build_dispatch(self.workbook)
        target = write_dispatch(self.root / "nested" / "dispatch.json", dispatch)
        self.assertTrue(target.exists())
        loaded = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(loaded["employee_count"], 2)

    def test_cli_writes_file_and_returns_zero(self) -> None:
        output = self.root / "out" / "dispatch.json"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(
                [
                    "--file",
                    str(self.workbook),
                    "--out",
                    str(output),
                    "--timezone",
                    "Africa/Lagos",
                    "--now",
                    "2026-12-03T16:00:00",
                    "--log-dir",
                    str(self.root / "logs"),
                ]
            )
        self.assertEqual(code, 0)
        self.assertTrue(output.exists())
        self.assertIn("[prepare]", stdout.getvalue())
        self.assertNotIn("ada@example.com", stdout.getvalue())

    def test_cli_fail_on_row_errors(self) -> None:
        workbook = make_workbook(
            self.root / "bad.xlsx",
            [
                ["EMP-001", "Ada", "Female", "ada@example.com", "Finance"],
                ["EMP-002", "Grace", "Female", "bad", "Operations"],
            ],
        )
        output = self.root / "dispatch.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(
                [
                    "--file",
                    str(workbook),
                    "--out",
                    str(output),
                    "--fail-on-row-errors",
                    "--log-dir",
                    str(self.root / "logs"),
                ]
            )
        self.assertEqual(code, 1)
        self.assertTrue(output.exists())

    def test_resolve_now_attaches_timezone(self) -> None:
        moment = resolve_now("Africa/Lagos", datetime(2026, 12, 3, 16, 0))
        self.assertEqual(moment.utcoffset().total_seconds(), 3600)


if __name__ == "__main__":
    unittest.main()
