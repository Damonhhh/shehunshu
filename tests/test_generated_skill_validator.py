from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skill" / "shehunshu" / "scripts" / "validate_generated_skills.ps1"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "generated-skills"
OFFICIAL_VALIDATOR = (
    Path.home()
    / ".codex"
    / "skills"
    / ".system"
    / "skill-creator"
    / "scripts"
    / "quick_validate.py"
)


def run_validator(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            "-Root",
            str(root),
            "-ValidatorPath",
            str(OFFICIAL_VALIDATOR),
        ],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )


class GeneratedSkillValidatorTests(unittest.TestCase):
    def test_valid_generated_skill_exits_zero(self) -> None:
        result = run_validator(FIXTURES / "valid-skill")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_invalid_generated_skill_reports_path_and_unexpected_keys(self) -> None:
        result = run_validator(FIXTURES / "invalid-skill")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("invalid-skill", result.stdout)
        self.assertIn("Unexpected key(s)", result.stdout + result.stderr)

    def test_empty_root_fails_clearly(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            result = run_validator(Path(temporary_directory))

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("No SKILL.md files found", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
