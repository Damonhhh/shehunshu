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
    def write_skill(self, root: Path, directory_name: str, frontmatter: str) -> Path:
        skill_directory = root / directory_name
        skill_directory.mkdir()
        (skill_directory / "SKILL.md").write_text(
            "---\n" + frontmatter + "\n---\n\n# Fixture\n", encoding="utf-8"
        )
        return skill_directory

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

    def test_name_rejects_underscore_and_directory_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            skill = self.write_skill(
                Path(temporary_directory),
                "bad_name",
                "name: bad_name\ndescription: A valid-length description.",
            )
            result = run_portable(skill)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("hyphen-case", result.stdout + result.stderr)

    def test_non_string_yaml_scalars_and_collections_are_rejected(self) -> None:
        invalid_values = ("123", "true", "null", "[one, two]", "{kind: value}")
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for index, invalid_value in enumerate(invalid_values):
                skill = self.write_skill(
                    root,
                    f"scalar-{index}",
                    f"name: scalar-{index}\ndescription: {invalid_value}",
                )
                result = run_portable(skill)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("string", result.stdout + result.stderr)

    def test_unclosed_quoted_scalar_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            skill = self.write_skill(
                Path(temporary_directory),
                "unclosed-quote",
                'name: unclosed-quote\ndescription: "unfinished',
            )
            result = run_portable(skill)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("quote", result.stdout + result.stderr)

    def test_description_rejects_empty_too_long_and_angle_brackets(self) -> None:
        invalid_values = ('""', "x" * 1025, "Use when <unsafe> markup appears")
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for index, invalid_value in enumerate(invalid_values):
                skill = self.write_skill(
                    root,
                    f"description-{index}",
                    f"name: description-{index}\ndescription: {invalid_value}",
                )
                result = run_portable(skill)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Description", result.stdout + result.stderr)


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

    def track_bytes(self, relative_path: str, content: bytes) -> None:
        path = self.repo / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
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

    def test_home_like_url_is_not_a_private_path(self) -> None:
        self.track("links.txt", "https://example.test/home/docs\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unicode_git_filename_is_scanned_without_quoting(self) -> None:
        assignment = "pass" + "word=p@ss-special!"
        self.track("资料.txt", assignment)

        result = self.run_scan()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("资料.txt:1", result.stdout + result.stderr)

    def test_credentials_are_detected_across_supported_encodings(self) -> None:
        assignments = "pass" + "word=p@ss word!?\nsec" + "ret=$value:part\napi_key=abcd:efgh\n"
        encoded_files = {
            "utf8-bom.txt": b"\xef\xbb\xbf" + assignments.encode("utf-8"),
            "utf16-le-bom.txt": b"\xff\xfe" + assignments.encode("utf-16-le"),
            "utf16-be-bom.txt": b"\xfe\xff" + assignments.encode("utf-16-be"),
            "utf16-le-no-bom.txt": assignments.encode("utf-16-le"),
        }
        for name, content in encoded_files.items():
            self.track_bytes(name, content)

        result = self.run_scan()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        output = result.stdout + result.stderr
        for name in encoded_files:
            self.assertIn(f"{name}:1", output)
            self.assertIn(f"{name}:2", output)
            self.assertIn(f"{name}:3", output)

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

    def test_readme_referenced_documentation_image_is_public_safe(self) -> None:
        public_asset = "docs/assets/project-hero.png"
        self.track_bytes(public_asset, b"\x89PNG\r\n\x1a\nsynthetic-public-asset")
        self.track("README.md", f"![Project hero]({public_asset})\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unreferenced_or_out_of_scope_images_remain_private(self) -> None:
        self.track_bytes(
            "docs/assets/unreferenced.png",
            b"\x89PNG\r\n\x1a\nsynthetic-unreferenced-asset",
        )
        self.track_bytes(
            "screenshots/referenced.png",
            b"\x89PNG\r\n\x1a\nsynthetic-private-screenshot",
        )
        self.track("README.md", "![Screenshot](screenshots/referenced.png)\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        output = result.stdout + result.stderr
        self.assertIn("docs/assets/unreferenced.png", output)
        self.assertIn("screenshots/referenced.png", output)

    def test_documentation_image_reference_must_match_the_exact_path(self) -> None:
        public_asset = "docs/assets/project-hero.png"
        self.track_bytes(public_asset, b"\x89PNG\r\n\x1a\nsynthetic-public-asset")
        self.track("README.md", f"![Wrong target]({public_asset}.backup)\n")

        result = self.run_scan()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(public_asset, result.stdout + result.stderr)


class PublicValidatorTests(unittest.TestCase):
    def test_public_gate_defaults_to_its_own_repository_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            result = subprocess.run(
                [
                    POWERSHELL,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(PUBLIC_VALIDATOR),
                    "-SkipUnitTests",
                ],
                cwd=temporary_directory,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Public repository validation passed", result.stdout)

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
