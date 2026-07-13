import json
import os
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PIPELINE_TERMINALS = {
    "knowledge_complete",
    "skill_complete",
    "both_complete",
    "archive_complete",
}
PIPELINE_STATUSES = {
    "initialized",
    "ingesting",
    "needs_source_review",
    "analyzed",
    "waiting_for_route_confirmation",
    "extracting",
    "waiting_for_candidate_confirmation",
    "building",
    "testing",
    *PIPELINE_TERMINALS,
    "failed_recoverable",
    "failed_terminal",
}
COMMON_BRAIN_STATES = {
    "raw_input",
    "identified",
    "distilled",
    "invoked",
    "archived",
}
DELIVERY_MODES = {"knowledge", "skill", "both", "archive"}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_state(
    run_id: str,
    source_fingerprint: str,
    delivery_mode: str,
) -> dict[str, Any]:
    if delivery_mode not in DELIVERY_MODES:
        raise ValueError(f"unsupported delivery mode: {delivery_mode}")
    return {
        "schema_version": 1,
        "run_id": run_id,
        "source_fingerprint": source_fingerprint,
        "delivery_mode": delivery_mode,
        "pipeline_status": "initialized",
        "common_brain_state": "raw_input",
        "stages": {},
        "user_gates": {},
        "artifacts": [],
        "errors": [],
        "next_action": "ingest_source",
        "updated_at": now_utc(),
    }


def transition(
    state: dict[str, Any],
    pipeline_status: str,
    common_brain_state: str,
    next_action: str,
) -> dict[str, Any]:
    if pipeline_status not in PIPELINE_STATUSES:
        raise ValueError(f"invalid pipeline_status: {pipeline_status}")
    if common_brain_state not in COMMON_BRAIN_STATES:
        raise ValueError(f"unsupported common brain state: {common_brain_state}")
    updated = deepcopy(state)
    updated["pipeline_status"] = pipeline_status
    updated["common_brain_state"] = common_brain_state
    updated["next_action"] = next_action
    updated["updated_at"] = now_utc()
    return updated


def render_markdown(state: dict[str, Any]) -> str:
    fields = (
        "run_id",
        "delivery_mode",
        "pipeline_status",
        "common_brain_state",
        "next_action",
        "updated_at",
    )
    lines = ["# Pipeline State", ""]
    lines.extend(f"- {field}: {state[field]}" for field in fields)
    return "\n".join(lines) + "\n"


def _atomic_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=path.name,
        suffix=".tmp",
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8", newline="\n") as temp_file:
            temp_file.write(content)
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def write_state(
    directory: Path,
    state: dict[str, Any],
) -> tuple[Path, Path]:
    """Persist state snapshots with JSON committed first.

    JSON is authoritative and is committed before Markdown. Each file is replaced
    atomically, but the pair is not transactional. If Markdown replacement fails,
    it can be rebuilt from JSON.
    """
    json_path = directory / "PIPELINE_STATE.json"
    markdown_path = directory / "PIPELINE_STATE.md"
    json_text = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    _atomic_text(json_path, json_text)
    _atomic_text(markdown_path, render_markdown(state))
    return json_path, markdown_path
