from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = shutil.which("powershell") or "powershell"
PORTABLE_VALIDATOR = REPO_ROOT / "scripts" / "validate_skill.py"
PRIVACY_SCAN = REPO_ROOT / "scripts" / "privacy_scan.ps1"
PUBLIC_VALIDATOR = REPO_ROOT / "scripts" / "validate_public_repo.ps1"
VALID_SKILL = REPO_ROOT / "tests" / "fixtures" / "generated-skills" / "valid-skill"
INVALID_SKILL = REPO_ROOT / "tests" / "fixtures" / "generated-skills" / "invalid-skill"


def run_portable(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["python", "-X", "utf8", str(PORTABLE_VALIDATOR), str(path)],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )


class PortableSkillValidatorTests(unittest.TestCase):
    def test_root_skill_and_references_are_valid(self) -> None:
        result = run_portable(REPO_ROOT / "skill" / "shehunshu")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_valid_generated_fixture_is_accepted_recursively(self) -> None:
        result = run_portable(VALID_SKILL.parent)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("invalid-skill", result.stdout + result.stderr)
        valid_only = run_portable(VALID_SKILL)
        self.assertEqual(valid_only.returncode, 0, valid_only.stdout + valid_only.stderr)

    def test_unexpected_frontmatter_key_is_rejected(self) -> None:
        result = run_portable(INVALID_SKILL)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Unexpected key(s)", result.stdout + result.stderr)


class PrivacyScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.repo = Path(self.temporary.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_scan(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                POWERSHELL,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(PRIVACY_SCAN),
                "-RepoRoot",
                str(self.repo),
            ],
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

    def track(self, relative_path: str, content: str) -> None:
        path = self.repo / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", relative_path], check=True)

    def test_clean_tracked_files_pass(self) -> None:
        self.track("README.md", "Public and synthetic.\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_untracked_forbidden_content_is_ignored_when_git_exists(self) -> None:
        private_path = "Z:" + chr(92) + "Users" + chr(92) + "Example" + chr(92) + "private.txt"
        (self.repo / "untracked.txt").write_text(private_path, encoding="utf-8")
        self.track("README.md", "Tracked and public.\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_directory_without_git_scans_files_and_excludes_dot_git(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            no_git_root = Path(temporary_directory)
            (no_git_root / "README.md").write_text("Public and synthetic.\n", encoding="utf-8")
            ignored_git = no_git_root / ".git"
            ignored_git.mkdir()
            private_path = "Z:" + chr(92) + "Users" + chr(92) + "Example" + chr(92) + "ignored.txt"
            (ignored_git / "internal.txt").write_text(private_path, encoding="utf-8")
            no_git_environment = os.environ.copy()
            no_git_environment["PATH"] = ""

            result = subprocess.run(
                [
                    POWERSHELL,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(PRIVACY_SCAN),
                    "-RepoRoot",
                    str(no_git_root),
                ],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
                env=no_git_environment,
            )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("Get" + "RelativePath", PRIVACY_SCAN.read_text(encoding="utf-8"))

    def test_private_path_reports_file_and_line(self) -> None:
        private_path = "Z:" + chr(92) + "Users" + chr(92) + "Example" + chr(92) + "private.txt"
        self.track("notes.txt", "safe\n" + private_path + "\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("notes.txt:2", result.stdout + result.stderr)

    def test_unix_user_home_reports_file_and_line(self) -> None:
        private_path = "/" + "home/example/private.txt"
        self.track("notes.txt", private_path + "\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("notes.txt:1", result.stdout + result.stderr)

    def test_secret_assignment_and_private_artifact_names_fail(self) -> None:
        secret_assignment = "api" + "_key = sk-example-secret-value"
        self.track("settings.txt", secret_assignment)
        self.track("private" + ".srt", "synthetic subtitle")
        self.track("private" + ".mp4", "synthetic media placeholder")
        self.track("profile" + ".json", "{}")

        result = self.run_scan()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        output = result.stdout + result.stderr
        self.assertIn("settings.txt:1", output)
        self.assertIn("private.srt", output)
        self.assertIn("private.mp4", output)
        self.assertIn("profile.json", output)


class PublicValidatorTests(unittest.TestCase):
    def test_portable_public_gate_runs_without_unit_test_recursion(self) -> None:
        result = subprocess.run(
            [
                POWERSHELL,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(PUBLIC_VALIDATOR),
                "-RepoRoot",
                str(REPO_ROOT),
                "-SkipUnitTests",
            ],
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Public repository validation passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
