from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


PROFILE_PATH_FIELDS = {"temp_root", "codex_skills_root"}


def windows_paths_equivalent(left: str, right: str) -> bool:
    """Compare Windows paths by filesystem identity, including a missing suffix."""
    normalized_left = os.path.normcase(os.path.abspath(os.path.normpath(left)))
    normalized_right = os.path.normcase(os.path.abspath(os.path.normpath(right)))
    if normalized_left == normalized_right:
        return True

    left_path = Path(left)
    right_path = Path(right)
    while True:
        try:
            if left_path.exists() and right_path.exists():
                return os.path.samefile(left_path, right_path)
        except OSError:
            return False

        if os.path.normcase(left_path.name) != os.path.normcase(right_path.name):
            return False

        left_parent = left_path.parent
        right_parent = right_path.parent
        if left_parent == left_path or right_parent == right_path:
            return False
        left_path = left_parent
        right_path = right_parent


def assert_profile_matches(
    test_case: unittest.TestCase,
    actual: dict[str, object],
    expected: dict[str, object],
) -> None:
    test_case.assertEqual(set(actual), set(expected))
    for key, expected_value in expected.items():
        actual_value = actual[key]
        test_case.assertIs(type(actual_value), type(expected_value), key)
        if key in PROFILE_PATH_FIELDS:
            test_case.assertTrue(
                windows_paths_equivalent(str(actual_value), str(expected_value)),
                f"{key}: {actual_value!r} is not the same path as {expected_value!r}",
            )
        else:
            test_case.assertEqual(actual_value, expected_value, key)


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPO_ROOT / "scripts" / "install.ps1"
POWERSHELL = shutil.which("powershell") or "powershell"


class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.install_root = self.root / "skills" / "shehunshu"
        self.profile_path = self.root / "config" / "profile.json"
        self.temp_root = self.root / "work"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_windows_path_equivalence_uses_filesystem_identity(self) -> None:
        short_form = str(Path("RUNNER~1") / "work")
        long_form = str(Path("runneradmin") / "work")

        with (
            patch.object(Path, "exists", return_value=True),
            patch.object(os.path, "samefile", return_value=True) as samefile,
        ):
            self.assertTrue(windows_paths_equivalent(short_form, long_form))

        samefile.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "Windows 8.3 aliases are platform-specific")
    def test_windows_path_equivalence_accepts_available_short_and_long_aliases(self) -> None:
        import ctypes

        long_buffer = ctypes.create_unicode_buffer(32768)
        long_length = ctypes.windll.kernel32.GetLongPathNameW(  # type: ignore[attr-defined]
            str(self.root), long_buffer, len(long_buffer)
        )
        if not long_length:
            self.skipTest("GetLongPathNameW is unavailable for the temporary directory")

        short_buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetShortPathNameW(  # type: ignore[attr-defined]
            long_buffer.value, short_buffer, len(short_buffer)
        )
        if not length:
            self.skipTest("GetShortPathNameW is unavailable for the temporary directory")

        long_root = Path(long_buffer.value)
        short_root = Path(short_buffer.value)
        if os.path.normcase(str(short_root)) == os.path.normcase(str(long_root)):
            self.skipTest("8.3 short names are not enabled for the temporary directory")

        self.assertTrue(windows_paths_equivalent(str(short_root), str(long_root)))
        self.assertTrue(
            windows_paths_equivalent(
                str(short_root / "not-created"),
                str(long_root / "not-created"),
            )
        )

    def test_profile_match_keeps_non_path_fields_strict(self) -> None:
        expected = {"temp_root": str(self.temp_root), "model": "small"}
        actual = {"temp_root": str(self.temp_root), "model": "base"}

        with self.assertRaises(AssertionError):
            assert_profile_matches(self, actual, expected)

    def run_installer(
        self,
        *,
        force: bool = False,
        profile_path: Path | None = None,
        model: str | None = "model-test",
    ) -> subprocess.CompletedProcess[str]:
        selected_profile_path = profile_path or self.profile_path
        command = [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(INSTALLER),
            "-RepoRoot",
            str(REPO_ROOT),
            "-InstallRoot",
            str(self.install_root),
            "-ProfilePath",
            str(selected_profile_path),
            "-TempRoot",
            str(self.temp_root),
            "-Ffmpeg",
            "ffmpeg-test",
            "-Ffprobe",
            "ffprobe-test",
            "-AsrPython",
            "python-test",
            "-CudaRuntime",
            "cuda-test",
            "-CommonBrainRoot",
            "brain-test",
            "-AssetWriter",
            "writer-test",
            "-CommonBrainValidator",
            "validator-test",
        ]
        if model is not None:
            command.extend(["-Model", model])
        if force:
            command.append("-Force")
        return subprocess.run(
            command,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

    def test_default_model_is_small_and_readme_examples_match(self) -> None:
        result = self.run_installer(model=None)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        profile = json.loads(self.profile_path.read_text(encoding="utf-8"))
        self.assertEqual(profile["model"], "small")
        for readme_name in ("README.md", "README.en.md"):
            readme = (REPO_ROOT / readme_name).read_text(encoding="utf-8")
            self.assertIn('-Model "small"', readme, readme_name)

    def test_first_install_copies_skill_and_writes_utf8_profile(self) -> None:
        result = self.run_installer()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.install_root / "SKILL.md").is_file())
        profile_bytes = self.profile_path.read_bytes()
        self.assertFalse(profile_bytes.startswith(b"\xef\xbb\xbf"))
        profile = json.loads(profile_bytes.decode("utf-8"))
        assert_profile_matches(
            self,
            profile,
            {
                "temp_root": str(self.temp_root),
                "ffmpeg": "ffmpeg-test",
                "ffprobe": "ffprobe-test",
                "asr_python": "python-test",
                "cuda_runtime": "cuda-test",
                "model": "model-test",
                "compute_type_gpu": "int8_float16",
                "compute_type_cpu": "int8",
                "codex_skills_root": str(self.install_root.parent),
                "common_brain_root": "brain-test",
                "asset_writer": "writer-test",
                "common_brain_validator": "validator-test",
            },
        )

    def test_second_install_without_force_fails_without_changes(self) -> None:
        self.assertEqual(self.run_installer().returncode, 0)
        marker = self.install_root / "local-marker.txt"
        marker.write_text("keep", encoding="utf-8")
        old_profile = self.profile_path.read_bytes()

        result = self.run_installer()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")
        self.assertEqual(self.profile_path.read_bytes(), old_profile)
        self.assertEqual(list(self.install_root.parent.glob(".shehunshu.staging.*")), [])

    def test_force_backs_up_existing_target_before_replacement(self) -> None:
        self.assertEqual(self.run_installer().returncode, 0)
        marker = self.install_root / "local-marker.txt"
        marker.write_text("backup-me", encoding="utf-8")

        result = self.run_installer(force=True)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        backups = list(self.install_root.parent.glob("shehunshu.backup.*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "local-marker.txt").read_text(encoding="utf-8"), "backup-me")
        self.assertFalse((self.install_root / "local-marker.txt").exists())
        self.assertTrue((self.install_root / "SKILL.md").is_file())
        self.assertEqual(list(self.install_root.parent.glob(".shehunshu.staging.*")), [])

    def deny_profile_delete(self) -> str:
        user = subprocess.run(
            ["whoami"], text=True, encoding="utf-8", capture_output=True, check=True
        ).stdout.strip()
        subprocess.run(
            ["icacls", str(self.profile_path), "/deny", f"{user}:(D)"],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=True,
        )
        return user

    def restore_profile_acl(self, user: str) -> None:
        subprocess.run(
            ["icacls", str(self.profile_path), "/remove:d", user],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=True,
        )

    def assert_no_transaction_residue(self) -> None:
        patterns = (
            ".shehunshu.staging.*",
            ".shehunshu.rollback.*",
            ".profile.staging.*",
            ".profile.rollback.*",
        )
        roots = {self.install_root.parent, self.profile_path.parent}
        for root in roots:
            for pattern in patterns:
                self.assertEqual(list(root.glob(pattern)), [], f"residue for {pattern}")

    def test_force_profile_commit_failure_restores_old_skill_and_profile(self) -> None:
        self.assertEqual(self.run_installer().returncode, 0)
        marker = self.install_root / "old-skill.txt"
        marker.write_text("old-skill", encoding="utf-8")
        old_profile = self.profile_path.read_bytes()
        user = self.deny_profile_delete()
        try:
            result = self.run_installer(force=True)
        finally:
            self.restore_profile_acl(user)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(marker.read_text(encoding="utf-8"), "old-skill")
        self.assertEqual(self.profile_path.read_bytes(), old_profile)
        self.assertEqual(list(self.install_root.parent.glob("shehunshu.backup.*")), [])
        self.assert_no_transaction_residue()

    def test_first_skill_install_profile_failure_leaves_no_skill(self) -> None:
        self.profile_path.parent.mkdir(parents=True)
        self.profile_path.write_bytes(b"old-profile")
        old_profile = self.profile_path.read_bytes()
        user = self.deny_profile_delete()
        try:
            result = self.run_installer()
        finally:
            self.restore_profile_acl(user)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse(self.install_root.exists())
        self.assertEqual(self.profile_path.read_bytes(), old_profile)
        self.assertEqual(list(self.install_root.parent.glob("shehunshu.backup.*")), [])
        self.assert_no_transaction_residue()

    def test_profile_inside_install_root_fails_without_filesystem_changes_and_retry_succeeds(self) -> None:
        before = sorted(path.relative_to(self.root) for path in self.root.rglob("*"))
        overlapping_profile = self.install_root / "profile.json"

        result = self.run_installer(profile_path=overlapping_profile)

        after = sorted(path.relative_to(self.root) for path in self.root.rglob("*"))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(after, before)
        retry = self.run_installer()
        self.assertEqual(retry.returncode, 0, retry.stdout + retry.stderr)


if __name__ == "__main__":
    unittest.main()
