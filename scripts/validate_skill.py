#!/usr/bin/env python3
"""Portable structural validator for Codex skills in this repository."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ALLOWED_FRONTMATTER = {"name", "description"}
PACKAGE_REQUIRED_FILES = (
    "agents/openai.yaml",
    "profile.example.json",
    "references/skill-pack-ria-tv.md",
    "references/extractors.md",
    "references/routes-and-common-brain.md",
    "references/video-ingestion.md",
    "references/testing.md",
    "references/provenance.md",
    "assets/templates/source-packet.md",
    "assets/templates/analysis.md",
    "assets/templates/generated-skill.md",
    "assets/templates/test-prompts.json",
    "scripts/shehunshu_profile.py",
    "scripts/shehunshu_pipeline_state.py",
    "scripts/shehunshu_video_ingest.py",
    "scripts/validate_generated_skills.ps1",
)
EXPECTED_INTERFACE = {
    "display_name": "摄魂术",
    "short_description": "蒸馏长内容并路由为可复用知识资产或经过测试的可调用技能",
}


def parse_frontmatter(skill_file: Path) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    try:
        text = skill_file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        return {}, [f"{skill_file}: cannot read UTF-8 text: {error}"]

    lines = text.splitlines()
    if not lines or lines[0] != "---":
        return {}, [f"{skill_file}: missing opening frontmatter delimiter"]
    try:
        closing = lines.index("---", 1)
    except ValueError:
        return {}, [f"{skill_file}: missing closing frontmatter delimiter"]

    values: dict[str, str] = {}
    for line_number, line in enumerate(lines[1:closing], start=2):
        if not line.strip() or ":" not in line:
            errors.append(f"{skill_file}:{line_number}: frontmatter must be key: value")
            continue
        key, raw_value = line.split(":", 1)
        key = key.strip()
        value = raw_value.strip()
        if value.startswith(("[", "{")) or value in {"", "null", "true", "false"}:
            errors.append(f"{skill_file}:{line_number}: {key} must be a non-empty string")
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value

    unexpected = sorted(set(values) - ALLOWED_FRONTMATTER)
    if unexpected:
        errors.append(f"{skill_file}: Unexpected key(s): {', '.join(unexpected)}")
    missing = sorted(ALLOWED_FRONTMATTER - set(values))
    if missing:
        errors.append(f"{skill_file}: missing key(s): {', '.join(missing)}")
    return values, errors


def validate_local_links(skill_file: Path) -> list[str]:
    errors: list[str] = []
    text = skill_file.read_text(encoding="utf-8")
    for raw_target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
        target = raw_target.split("#", 1)[0].strip()
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        if not (skill_file.parent / target).resolve().exists():
            errors.append(f"{skill_file}: missing referenced file: {target}")
    return errors


def validate_package(skill_directory: Path) -> list[str]:
    errors = [
        f"{skill_directory}: missing required file: {relative}"
        for relative in PACKAGE_REQUIRED_FILES
        if not (skill_directory / relative).is_file()
    ]
    interface_path = skill_directory / "agents" / "openai.yaml"
    if not interface_path.is_file():
        return errors
    interface_text = interface_path.read_text(encoding="utf-8")
    for key, expected in EXPECTED_INTERFACE.items():
        if not re.search(rf"^\s*{re.escape(key)}:\s*[\"']?{re.escape(expected)}[\"']?\s*$", interface_text, re.MULTILINE):
            errors.append(f"{interface_path}: expected {key} literal is missing")
    if not re.search(r'^\s*default_prompt:\s*["\'].*\$shehunshu.*["\']\s*$', interface_text, re.MULTILINE):
        errors.append(f"{interface_path}: default_prompt must contain literal $shehunshu")
    return errors


def validate_skill_file(skill_file: Path) -> list[str]:
    values, errors = parse_frontmatter(skill_file)
    name = values.get("name")
    if name and skill_file.parent.name != name:
        errors.append(
            f"{skill_file}: directory name '{skill_file.parent.name}' does not match skill name '{name}'"
        )
    errors.extend(validate_local_links(skill_file))
    if name == "shehunshu":
        errors.extend(validate_package(skill_file.parent))
    return errors


def find_skill_files(root: Path) -> list[Path]:
    if root.is_file() and root.name == "SKILL.md":
        return [root]
    direct = root / "SKILL.md"
    if direct.is_file():
        return [direct]
    return sorted(root.rglob("SKILL.md")) if root.is_dir() else []


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: validate_skill.py <skill-file-or-root>", file=sys.stderr)
        return 2
    root = Path(argv[1]).resolve()
    skill_files = find_skill_files(root)
    if not skill_files:
        print(f"No SKILL.md files found under: {root}", file=sys.stderr)
        return 1

    errors: list[str] = []
    for skill_file in skill_files:
        errors.extend(validate_skill_file(skill_file))
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print(f"Validated {len(skill_files)} skill(s) with portable checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
