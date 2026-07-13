import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skill" / "shehunshu" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from shehunshu_pipeline_state import (
    COMMON_BRAIN_STATES,
    PIPELINE_STATUSES,
    PIPELINE_TERMINALS,
    new_state,
    transition,
    write_state,
)


class PipelineStateTests(unittest.TestCase):
    def test_new_state_and_transitions_track_both_state_layers(self) -> None:
        state = new_state("run-1", "sha256:abc", "knowledge")

        knowledge_complete = transition(
            state,
            "knowledge_complete",
            "distilled",
            "none",
        )

        self.assertEqual(knowledge_complete["pipeline_status"], "knowledge_complete")
        self.assertEqual(knowledge_complete["common_brain_state"], "distilled")
        self.assertEqual(knowledge_complete["next_action"], "none")
        self.assertEqual(state["pipeline_status"], "initialized")
        self.assertEqual(state["common_brain_state"], "raw_input")

    def test_write_state_writes_json_and_markdown(self) -> None:
        state = new_state("run-2", "sha256:def", "archive")

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            existing_json = root / "PIPELINE_STATE.json"
            existing_markdown = root / "PIPELINE_STATE.md"
            existing_json.write_text('{"run_id": "old"}\n', encoding="utf-8")
            existing_markdown.write_text("old markdown\n", encoding="utf-8")

            json_path, markdown_path = write_state(root, state)

            self.assertEqual(json_path.name, "PIPELINE_STATE.json")
            self.assertEqual(markdown_path.name, "PIPELINE_STATE.md")
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))["run_id"], "run-2")
            self.assertIn("archive", markdown_path.read_text(encoding="utf-8"))

    def test_json_replace_failure_preserves_old_files_and_cleans_temp_file(self) -> None:
        state = new_state("run-json-failure", "sha256:json", "knowledge")

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            json_path = root / "PIPELINE_STATE.json"
            markdown_path = root / "PIPELINE_STATE.md"
            json_path.write_text("old json\n", encoding="utf-8")
            markdown_path.write_text("old markdown\n", encoding="utf-8")

            with patch(
                "shehunshu_pipeline_state.os.replace",
                side_effect=OSError("replace failed"),
            ):
                with self.assertRaisesRegex(OSError, "replace failed"):
                    write_state(root, state)

            self.assertEqual(json_path.read_text(encoding="utf-8"), "old json\n")
            self.assertEqual(markdown_path.read_text(encoding="utf-8"), "old markdown\n")
            self.assertEqual(list(root.glob("*.tmp")), [])

    def test_markdown_replace_failure_leaves_authoritative_json_committed(self) -> None:
        state = new_state("run-markdown-failure", "sha256:markdown", "archive")

        for old_markdown in ("old markdown\n", None):
            with self.subTest(markdown_existed=old_markdown is not None):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir)
                    json_path = root / "PIPELINE_STATE.json"
                    markdown_path = root / "PIPELINE_STATE.md"
                    json_path.write_text('{"run_id": "old"}\n', encoding="utf-8")
                    if old_markdown is not None:
                        markdown_path.write_text(old_markdown, encoding="utf-8")

                    real_replace = os.replace

                    def fail_markdown_replace(source: Path, target: Path) -> None:
                        if Path(target) == markdown_path:
                            raise OSError("markdown replace failed")
                        real_replace(source, target)

                    with patch(
                        "shehunshu_pipeline_state.os.replace",
                        side_effect=fail_markdown_replace,
                    ):
                        with self.assertRaisesRegex(OSError, "markdown replace failed"):
                            write_state(root, state)

                    written_json = json.loads(json_path.read_text(encoding="utf-8"))
                    self.assertEqual(written_json["run_id"], "run-markdown-failure")
                    if old_markdown is None:
                        self.assertFalse(markdown_path.exists())
                    else:
                        self.assertEqual(
                            markdown_path.read_text(encoding="utf-8"),
                            old_markdown,
                        )
                    self.assertEqual(list(root.glob("*.tmp")), [])

    def test_write_state_documents_json_authority_and_failure_recovery(self) -> None:
        documentation = write_state.__doc__ or ""

        self.assertIn("JSON is authoritative", documentation)
        self.assertIn("not transactional", documentation)
        self.assertIn("rebuilt from JSON", documentation)

    def test_new_state_contains_authoritative_defaults(self) -> None:
        state = new_state("run-3", "sha256:ghi", "both")

        self.assertEqual(
            state,
            {
                "schema_version": 1,
                "run_id": "run-3",
                "source_fingerprint": "sha256:ghi",
                "delivery_mode": "both",
                "pipeline_status": "initialized",
                "common_brain_state": "raw_input",
                "stages": {},
                "user_gates": {},
                "artifacts": [],
                "errors": [],
                "next_action": "ingest_source",
                "updated_at": state["updated_at"],
            },
        )
        self.assertTrue(state["updated_at"].endswith("+00:00"))

    def test_new_state_rejects_unknown_delivery_mode(self) -> None:
        with self.assertRaises(ValueError):
            new_state("run-4", "sha256:jkl", "unknown")

    def test_transition_rejects_unknown_common_brain_state(self) -> None:
        state = new_state("run-5", "sha256:mno", "skill")

        with self.assertRaises(ValueError):
            transition(state, "skill_complete", "unknown", "none")

    def test_transition_rejects_unknown_pipeline_status(self) -> None:
        state = new_state("run-6", "sha256:pqr", "knowledge")

        with self.assertRaisesRegex(ValueError, "invalid pipeline_status"):
            transition(state, "knowlege_complete", "distilled", "none")

    def test_state_constants_match_contract(self) -> None:
        self.assertEqual(
            PIPELINE_TERMINALS,
            {"knowledge_complete", "skill_complete", "both_complete", "archive_complete"},
        )
        self.assertEqual(
            PIPELINE_STATUSES,
            {
                "initialized",
                "ingesting",
                "needs_source_review",
                "analyzed",
                "waiting_for_route_confirmation",
                "extracting",
                "waiting_for_candidate_confirmation",
                "building",
                "testing",
                "knowledge_complete",
                "skill_complete",
                "both_complete",
                "archive_complete",
                "failed_recoverable",
                "failed_terminal",
            },
        )
        self.assertEqual(
            COMMON_BRAIN_STATES,
            {"raw_input", "identified", "distilled", "invoked", "archived"},
        )


if __name__ == "__main__":
    unittest.main()
