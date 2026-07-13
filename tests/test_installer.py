from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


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
        self.assertEqual(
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
