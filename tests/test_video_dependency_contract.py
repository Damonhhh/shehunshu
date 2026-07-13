import inspect
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class VideoDependencyContractTests(unittest.TestCase):
    def test_public_video_dependency_is_pinned_and_installed_in_ci(self) -> None:
        requirements = (REPO_ROOT / "requirements-video.txt").read_text(
            encoding="utf-8"
        )
        workflow = (REPO_ROOT / ".github" / "workflows" / "validate.yml").read_text(
            encoding="utf-8"
        )

        self.assertEqual(requirements.strip(), "faster-whisper==1.2.1")
        self.assertIn("python -m pip install -r requirements-video.txt", workflow)

    def test_real_faster_whisper_supports_the_offline_contract(self) -> None:
        try:
            import faster_whisper
            from faster_whisper.tokenizer import _LANGUAGE_CODES
            from faster_whisper.utils import download_model
        except ModuleNotFoundError:
            self.skipTest("requirements-video.txt is installed by CI")

        self.assertEqual(faster_whisper.__version__, "1.2.1")
        parameter = inspect.signature(faster_whisper.WhisperModel).parameters[
            "local_files_only"
        ]
        self.assertIs(parameter.default, False)
        self.assertEqual(
            tuple(inspect.signature(faster_whisper.decode_audio).parameters)[:2],
            ("input_file", "sampling_rate"),
        )
        self.assertEqual(len(_LANGUAGE_CODES), 100)
        self.assertIn("en", _LANGUAGE_CODES)
        self.assertIn("zh", _LANGUAGE_CODES)
        self.assertNotIn("auto", _LANGUAGE_CODES)

        with tempfile.TemporaryDirectory() as empty_cache:
            with self.assertRaises(Exception) as raised:
                download_model(
                    "small",
                    local_files_only=True,
                    cache_dir=empty_cache,
                )

        self.assertEqual(type(raised.exception).__name__, "LocalEntryNotFoundError")


if __name__ == "__main__":
    unittest.main()
