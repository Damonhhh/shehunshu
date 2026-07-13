from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPO_ROOT / "scripts" / "install.ps1"


class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.install_root = self.root / "skills" / "shehunshu"
        self.profile_path = self.root / "config" / "profile.json"
        self.temp_root = self.root / "work"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_installer(self, *, force: bool = False) -> subprocess.CompletedProcess[str]:
        command = [
            "powershell",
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
            str(self.profile_path),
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
            "-Model",
            "model-test",
            "-CommonBrainRoot",
            "brain-test",
            "-AssetWriter",
            "writer-test",
            "-CommonBrainValidator",
            "validator-test",
        ]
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


if __name__ == "__main__":
    unittest.main()
