import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skill" / "shehunshu" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from shehunshu_pipeline_state import (
    COMMON_BRAIN_STATES,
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
            json_path, markdown_path = write_state(Path(temp_dir), state)

            self.assertEqual(json_path.name, "PIPELINE_STATE.json")
            self.assertEqual(markdown_path.name, "PIPELINE_STATE.md")
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))["run_id"], "run-2")
            self.assertIn("archive", markdown_path.read_text(encoding="utf-8"))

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

    def test_state_constants_match_contract(self) -> None:
        self.assertEqual(
            PIPELINE_TERMINALS,
            {"knowledge_complete", "skill_complete", "both_complete", "archive_complete"},
        )
        self.assertEqual(
            COMMON_BRAIN_STATES,
            {"raw_input", "identified", "distilled", "invoked", "archived"},
        )


if __name__ == "__main__":
    unittest.main()
