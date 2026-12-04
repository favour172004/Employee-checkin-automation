"""Structural tests for the importable n8n workflows.

These do not run n8n (it is not installed here). They catch broken JSON,
dangling connections, duplicate node names, and a few wiring mistakes that
would only appear when the workflow runs.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

WORKFLOW_DIR = Path(__file__).resolve().parent.parent / "n8n"
DISPATCH = WORKFLOW_DIR / "daily-checkin-dispatch.json"
COLLECT = WORKFLOW_DIR / "daily-checkin-collect.json"
ERRORS = WORKFLOW_DIR / "error-handler.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def nodes_by_name(workflow: dict) -> dict[str, dict]:
    return {node["name"]: node for node in workflow["nodes"]}


class WorkflowStructureTests(unittest.TestCase):
    def test_all_workflows_parse_with_unique_nodes_and_valid_links(self) -> None:
        for path in (DISPATCH, COLLECT, ERRORS):
            with self.subTest(path=path.name):
                workflow = load(path)
                names = [node["name"] for node in workflow["nodes"]]
                ids = [node["id"] for node in workflow["nodes"]]
                self.assertEqual(len(names), len(set(names)), "duplicate node name")
                self.assertEqual(len(ids), len(set(ids)), "duplicate node id")
                self.assertTrue(names)

                for source, outputs in workflow["connections"].items():
                    self.assertIn(source, names)
                    for links in outputs.get("main", []):
                        for link in links:
                            self.assertIn(link["node"], names)

                for node in workflow["nodes"]:
                    for key in ("id", "name", "type", "typeVersion", "position"):
                        self.assertIn(key, node)
                    self.assertEqual(len(node["position"]), 2)

    def test_dispatch_uses_a_numeric_index_instead_of_the_staff_id(self) -> None:
        workflow = load(DISPATCH)
        nodes = nodes_by_name(workflow)
        for name in ("Record dispatch", "Record failure"):
            command = nodes[name]["parameters"]["command"]
            self.assertIn("--index", command)
            self.assertNotIn("--staff-id", command)

        # The sender ID must come from Graph, not from the Teams message response,
        # so a minimal response cannot break reply filtering.
        self.assertIn("Get sender ID", nodes)
        self.assertIn("$('Get sender ID')", nodes["Record dispatch"]["parameters"]["command"])

    def test_dispatch_expands_employees_in_order(self) -> None:
        workflow = load(DISPATCH)
        code = nodes_by_name(workflow)["Expand employees"]["parameters"]["jsCode"]
        self.assertIn("employee_index", code)
        self.assertIn("employee", code)

    def test_dispatch_and_collect_run_at_the_expected_times(self) -> None:
        dispatch = load(DISPATCH)
        collect = load(COLLECT)
        dispatch_rule = nodes_by_name(dispatch)["Schedule 4 PM"]["parameters"]["rule"]
        collect_rule = nodes_by_name(collect)["Schedule reply checks"]["parameters"]["rule"]
        self.assertEqual(
            dispatch_rule["interval"][0]["expression"], "0 0 16 * * 1-5"
        )
        self.assertEqual(
            collect_rule["interval"][0]["expression"], "0 35 8,15-19 * * 1-5"
        )
        self.assertEqual(dispatch["settings"]["timezone"], "Africa/Lagos")
        self.assertEqual(collect["settings"]["timezone"], "Africa/Lagos")

    def test_loops_send_one_employee_or_chat_at_a_time(self) -> None:
        for path in (DISPATCH, COLLECT):
            with self.subTest(workflow=path.name):
                loop = nodes_by_name(load(path))["Loop Over Items"]
                self.assertEqual(loop["type"], "n8n-nodes-base.splitInBatches")
                self.assertEqual(loop["parameters"]["batchSize"], 1)

    def test_collect_reads_todays_chats_and_the_previous_batch_before_4pm(self) -> None:
        workflow = load(COLLECT)
        code = nodes_by_name(workflow)["Expand chats"]["parameters"]["jsCode"]
        self.assertIn("checkin_date", code)
        self.assertIn("today", code)
        self.assertIn("chat_id_encoded", code)
        # Before the 4 PM dispatch there is no batch for today yet, so the
        # collector must also scan the most recent earlier batch.
        self.assertIn("priorDates", code)
        self.assertIn("now.hour < 16", code)
        url = nodes_by_name(workflow)["Get chat messages"]["parameters"]["url"]
        self.assertIn("chat_id_encoded", url)

    def test_error_handler_is_an_error_trigger(self) -> None:
        workflow = load(ERRORS)
        nodes = nodes_by_name(workflow)
        self.assertIn("Error Trigger", nodes)
        self.assertEqual(nodes["Error Trigger"]["type"], "n8n-nodes-base.errorTrigger")

    def test_teams_credentials_are_selected_on_graph_nodes(self) -> None:
        for path, names in (
            (
                DISPATCH,
                {"Create 1:1 chat", "Send check-in message", "Get sender ID"},
            ),
            (COLLECT, {"Get chat messages"}),
        ):
            nodes = nodes_by_name(load(path))
            for name in names:
                with self.subTest(workflow=path.name, node=name):
                    parameters = nodes[name]["parameters"]
                    if "authentication" in parameters:
                        self.assertEqual(
                            parameters["authentication"], "predefinedCredentialType"
                        )
                        self.assertEqual(
                            parameters["nodeCredentialType"],
                            "microsoftTeamsOAuth2Api",
                        )
                    else:
                        self.assertTrue(nodes[name]["type"].endswith("microsoftTeams"))


if __name__ == "__main__":
    unittest.main()
