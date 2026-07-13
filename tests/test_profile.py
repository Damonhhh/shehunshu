import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skill" / "shehunshu" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from shehunshu_profile import load_profile


class LoadProfileTests(unittest.TestCase):
    def test_local_profile_overrides_example_and_preserves_other_values(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            example_path = root / "profile.example.json"
            local_path = root / "profile.json"
            example_path.write_text(
                json.dumps(
                    {
                        "temp_root": "~/.cache/shehunshu",
                        "ffmpeg": "ffmpeg",
                        "ffprobe": "ffprobe",
                        "asr_python": "python",
                        "model": "small",
                        "codex_skills_root": "~/.codex/skills",
                    }
                ),
                encoding="utf-8",
            )
            local_path.write_text(
                json.dumps({"temp_root": "custom"}),
                encoding="utf-8",
            )

            profile = load_profile(example_path, local_path)

            self.assertEqual(profile["temp_root"], "custom")
            self.assertEqual(profile["model"], "small")

    def test_missing_required_keys_raises_value_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            example_path = root / "profile.example.json"
            example_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "missing required profile keys"):
                load_profile(example_path, root / "missing-profile.json")


if __name__ == "__main__":
    unittest.main()
