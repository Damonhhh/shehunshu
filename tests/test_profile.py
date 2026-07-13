import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skill" / "shehunshu" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from shehunshu_profile import load_profile


VALID_PROFILE = {
    "temp_root": "~/.cache/shehunshu",
    "ffmpeg": "ffmpeg",
    "ffprobe": "ffprobe",
    "asr_python": "python",
    "model": "small",
    "codex_skills_root": "~/.codex/skills",
}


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

    def test_json_profiles_must_contain_objects(self) -> None:
        cases = (
            ("example-list", [], None),
            ("example-null", None, None),
            ("local-list", VALID_PROFILE, []),
            ("local-null", VALID_PROFILE, None),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for name, example_value, local_value in cases:
                with self.subTest(name=name):
                    example_path = root / f"{name}-example.json"
                    example_path.write_text(json.dumps(example_value), encoding="utf-8")
                    if name.startswith("local-"):
                        local_path = root / f"{name}-profile.json"
                        local_path.write_text(json.dumps(local_value), encoding="utf-8")
                        invalid_path = local_path
                    else:
                        local_path = root / f"{name}-missing.json"
                        invalid_path = example_path

                    with self.assertRaises(ValueError) as raised:
                        load_profile(example_path, local_path)

                    message = str(raised.exception)
                    self.assertIn(str(invalid_path), message)
                    self.assertIn("must contain a JSON object", message)

    def test_required_profile_values_must_be_non_empty_strings(self) -> None:
        required_keys = (
            "temp_root",
            "ffmpeg",
            "ffprobe",
            "asr_python",
            "model",
            "codex_skills_root",
        )
        invalid_values = (None, [], {}, "", " \t")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            example_path = root / "profile.example.json"
            for key in required_keys:
                for invalid_value in invalid_values:
                    with self.subTest(key=key, invalid_value=invalid_value):
                        profile = VALID_PROFILE.copy()
                        profile[key] = invalid_value
                        example_path.write_text(json.dumps(profile), encoding="utf-8")

                        with self.assertRaisesRegex(
                            ValueError,
                            f"profile key '{key}' must be a non-empty string",
                        ):
                            load_profile(example_path, root / "missing-profile.json")

    def test_environment_variable_selects_default_local_profile(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            example_path = root / "profile.example.json"
            local_path = root / "profile.json"
            example_path.write_text(json.dumps(VALID_PROFILE), encoding="utf-8")
            local_path.write_text(
                json.dumps({"temp_root": "from-environment"}),
                encoding="utf-8",
            )
            original_profile_path = os.environ.get("SHEHUNSHU_PROFILE")

            with patch.dict(
                os.environ,
                {"SHEHUNSHU_PROFILE": str(local_path)},
                clear=False,
            ):
                profile = load_profile(example_path, None)

            self.assertEqual(profile["temp_root"], "from-environment")
            self.assertEqual(
                os.environ.get("SHEHUNSHU_PROFILE"),
                original_profile_path,
            )


if __name__ == "__main__":
    unittest.main()
