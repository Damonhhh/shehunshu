import sys
import tempfile
import types
import unittest
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skill" / "shehunshu" / "scripts"
VIDEO_INGEST_REFERENCE = (
    Path(__file__).resolve().parents[1]
    / "skill"
    / "shehunshu"
    / "references"
    / "video-ingestion.md"
)
sys.path.insert(0, str(SCRIPTS_DIR))

from shehunshu_video_ingest import (
    choose_device,
    ensure_output_is_private,
    format_srt_time,
    main,
    probe_duration,
    qa_segments,
    sha256_file,
    transcribe,
    write_artifacts,
)


class VideoIngestPureFunctionTests(unittest.TestCase):
    def test_video_reference_uses_only_real_cli_parameters(self) -> None:
        reference = VIDEO_INGEST_REFERENCE.read_text(encoding="utf-8")
        documented_flags = set(re.findall(r"--[a-z-]+", reference))
        help_result = subprocess.run(
            ["python", "-X", "utf8", str(SCRIPTS_DIR / "shehunshu_video_ingest.py"), "--help"],
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

        self.assertEqual(help_result.returncode, 0, help_result.stdout + help_result.stderr)
        self.assertTrue(
            {
                "--input",
                "--output",
                "--model",
                "--ffprobe",
                "--language",
                "--cuda-runtime",
            }.issubset(documented_flags)
        )
        for flag in documented_flags:
            self.assertIn(flag, help_result.stdout, flag)

    def test_video_reference_omits_empty_optional_cuda_runtime(self) -> None:
        reference = VIDEO_INGEST_REFERENCE.read_text(encoding="utf-8")
        code_match = re.search(r"```powershell\n(.*?)\n```", reference, re.DOTALL)
        self.assertIsNotNone(code_match)
        powershell_code = code_match.group(1)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            scripts = root / "scripts"
            scripts.mkdir()
            capture_path = root / "captured-args.json"
            (scripts / "shehunshu_video_ingest.py").write_text(
                "import json, os, sys\n"
                "from pathlib import Path\n"
                "Path(os.environ['SHEHUNSHU_ARG_CAPTURE']).write_text(\n"
                "    json.dumps(sys.argv[1:]), encoding='utf-8'\n"
                ")\n",
                encoding="utf-8",
            )
            environment = os.environ.copy()
            environment["SHEHUNSHU_ARG_CAPTURE"] = str(capture_path)

            observed = {}
            for cuda_runtime in ("", "cuda-test"):
                (root / "profile.json").write_text(
                    json.dumps(
                        {
                            "asr_python": sys.executable,
                            "model": "small",
                            "ffprobe": "ffprobe-test",
                            "cuda_runtime": cuda_runtime,
                        }
                    ),
                    encoding="utf-8",
                )
                result = subprocess.run(
                    [
                        shutil.which("powershell") or "powershell",
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-Command",
                        powershell_code,
                    ],
                    cwd=root,
                    env=environment,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                observed[cuda_runtime] = json.loads(
                    capture_path.read_text(encoding="utf-8")
                )

        for arguments in observed.values():
            for index, argument in enumerate(arguments):
                if argument.startswith("--"):
                    self.assertLess(index + 1, len(arguments), argument)
                    self.assertFalse(arguments[index + 1].startswith("--"), argument)
        self.assertNotIn("--cuda-runtime", observed[""])
        cuda_index = observed["cuda-test"].index("--cuda-runtime")
        self.assertEqual(observed["cuda-test"][cuda_index + 1], "cuda-test")

    def test_choose_device_prefers_cuda_with_mixed_precision(self) -> None:
        self.assertEqual(choose_device(1), ("cuda", "int8_float16"))

    def test_choose_device_uses_cpu_int8_when_cuda_is_unavailable(self) -> None:
        self.assertEqual(choose_device(0), ("cpu", "int8"))

    def test_format_srt_time_rounds_to_milliseconds(self) -> None:
        self.assertEqual(format_srt_time(61.234), "00:01:01,234")

    def test_qa_segments_detects_a_long_middle_gap(self) -> None:
        qa = qa_segments(
            [
                {"start": 0.0, "end": 5.0, "avg_logprob": 0.0, "no_speech_prob": 0.0},
                {"start": 25.5, "end": 30.0, "avg_logprob": 0.0, "no_speech_prob": 0.0},
            ],
            duration=30.0,
        )

        self.assertEqual(
            set(qa),
            {
                "passed",
                "coverage_ratio",
                "long_gaps",
                "low_confidence_count",
                "high_no_speech_count",
            },
        )
        self.assertEqual(qa["coverage_ratio"], 0.3167)
        self.assertEqual(qa["long_gaps"], [{"start": 5.0, "end": 25.5, "seconds": 20.5}])
        self.assertFalse(qa["passed"])

    def test_sha256_file_hashes_files_larger_than_one_chunk(self) -> None:
        payload = (b"evidence\x00" * 120_000) + b"tail"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "source.bin"
            path.write_bytes(payload)

            self.assertEqual(sha256_file(path), hashlib.sha256(payload).hexdigest())

    def test_qa_segments_reports_coverage_tail_gap_and_quality_flags(self) -> None:
        segments = [
            {"id": 2, "start": 5.0, "end": 10.0, "avg_logprob": -1.01, "no_speech_prob": 0.6},
            {"id": 1, "start": 0.0, "end": 5.0, "avg_logprob": -1.0, "no_speech_prob": 0.61},
        ]

        qa = qa_segments(segments, duration=25.0)

        self.assertEqual(qa["coverage_ratio"], 0.4)
        self.assertEqual(qa["long_gaps"], [{"start": 10.0, "end": 25.0, "seconds": 15.0}])
        self.assertEqual(qa["low_confidence_count"], 1)
        self.assertEqual(qa["high_no_speech_count"], 1)
        self.assertFalse(qa["passed"])

    def test_qa_coverage_uses_clipped_interval_union_without_double_counting(self) -> None:
        clean = {"avg_logprob": 0.0, "no_speech_prob": 0.0}
        segments = [
            {"start": -5.0, "end": 15.0, **clean},
            {"start": 29.0, "end": 44.0, **clean},
            {"start": 58.0, "end": 73.0, **clean},
            {"start": 87.0, "end": 105.0, **clean},
            {"start": 0.0, "end": 15.0, **clean},
            {"start": 29.0, "end": 39.0, **clean},
        ]

        qa = qa_segments(segments, duration=100.0)

        self.assertEqual(qa["coverage_ratio"], 0.58)
        self.assertEqual(qa["long_gaps"], [])
        self.assertFalse(qa["passed"])

    def test_probe_duration_reads_ffprobe_json_as_utf8(self) -> None:
        completed = unittest.mock.Mock(stdout='{"format":{"duration":"61.25"}}')
        with patch("shehunshu_video_ingest.subprocess.run", return_value=completed) as run:
            duration = probe_duration("custom-ffprobe", Path("source.mp4"))

        self.assertEqual(duration, 61.25)
        run.assert_called_once_with(
            [
                "custom-ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                "source.mp4",
            ],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    @unittest.skipUnless(shutil.which("git"), "git is unavailable")
    def test_git_output_privacy_checks_real_artifacts_not_a_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = Path(temp_dir)
            subprocess.run(
                ["git", "init", "--quiet"],
                cwd=repository,
                check=True,
                capture_output=True,
                text=True,
            )
            output = repository / "evidence"

            with self.assertRaisesRegex(RuntimeError, "not ignored"):
                ensure_output_is_private(output)

            (repository / ".gitignore").write_text(
                ".shehunshu-evidence\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "not ignored"):
                ensure_output_is_private(output)

            (repository / ".gitignore").write_text("runs/\n", encoding="utf-8")
            ensure_output_is_private(repository / "runs" / "run-1")

    def test_write_artifacts_creates_the_seven_file_evidence_set(self) -> None:
        segments = [
            {
                "id": 0,
                "start": 0.0,
                "end": 3.25,
                "text": "你好，世界",
                "avg_logprob": -0.2,
                "no_speech_prob": 0.01,
                "words": [],
            }
        ]
        qa = qa_segments(segments, duration=3.25)
        metadata = {
            "_source_sha256": hashlib.sha256(b"source evidence").hexdigest(),
            "requested_device": "cuda",
            "actual_device": "cuda",
            "compute_type": "int8_float16",
            "fallback_reason": None,
            "detected_language": "zh",
            "language_probability": 0.99,
            "ctranslate2_version": "4.test",
            "faster_whisper_version": "1.test",
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "输入.mp4"
            source.write_bytes(b"source evidence")
            output = root / "run"

            returned_qa = write_artifacts(output, source, "small", 3.25, segments, metadata)

            expected_names = {
                "RUN_MANIFEST.json",
                "asr_raw.jsonl",
                "asr_raw.srt",
                "SOURCE_TRANSCRIPT_RAW.md",
                "SOURCE_TRANSCRIPT.md",
                "ASR_QA.md",
                "TERM_CORRECTIONS.md",
            }
            self.assertEqual({path.name for path in output.iterdir()}, expected_names)
            self.assertEqual(returned_qa, qa)
            manifest = json.loads((output / "RUN_MANIFEST.json").read_text(encoding="utf-8"))
            self.assertEqual(
                set(manifest),
                {
                    "source",
                    "source_sha256",
                    "duration_seconds",
                    "model",
                    "processed_at_utc",
                    "requested_device",
                    "actual_device",
                    "compute_type",
                    "fallback_reason",
                    "detected_language",
                    "language_probability",
                    "ctranslate2_version",
                    "faster_whisper_version",
                },
            )
            self.assertEqual(manifest["source"], str(source.resolve()))
            self.assertEqual(
                manifest["source_sha256"], hashlib.sha256(b"source evidence").hexdigest()
            )
            self.assertEqual(manifest["duration_seconds"], 3.25)
            self.assertEqual(manifest["ctranslate2_version"], "4.test")
            self.assertEqual(manifest["faster_whisper_version"], "1.test")
            self.assertNotIn("versions", manifest)
            self.assertIn("你好，世界", (output / "asr_raw.jsonl").read_text(encoding="utf-8"))
            self.assertNotIn("\\u4f60", (output / "asr_raw.jsonl").read_text(encoding="utf-8"))
            corrected = (output / "SOURCE_TRANSCRIPT.md").read_text(encoding="utf-8")
            self.assertIn("# Source Transcript (Corrected)", corrected)
            self.assertIn("not-yet-manually-corrected", corrected)
            qa_markdown = (output / "ASR_QA.md").read_text(encoding="utf-8")
            self.assertIn("coverage_ratio: 1.0", qa_markdown)
            self.assertIn("low_confidence_count: 0", qa_markdown)
            self.assertIn("high_no_speech_count: 0", qa_markdown)
            self.assertIn("long gaps: []", qa_markdown)
            self.assertEqual(
                (output / "TERM_CORRECTIONS.md").read_text(encoding="utf-8"),
                "# Term Corrections\n\n"
                "| Raw recognition | Correction | Timestamp | Evidence frame | Reason |\n"
                "|---|---|---|---|---|\n\n"
                "## Review status\n\n"
                "- status: pending\n"
                "- reviewed_by:\n"
                "- reviewed_at:\n",
            )

    def test_write_artifacts_refuses_to_overwrite_an_existing_evidence_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            output = root / "run"
            output.mkdir()
            transcript = output / "SOURCE_TRANSCRIPT.md"
            corrections = output / "TERM_CORRECTIONS.md"
            transcript.write_text("manual transcript\n", encoding="utf-8")
            corrections.write_text("manual corrections\n", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                write_artifacts(output, source, "small", 1.0, [], {})

            self.assertEqual(transcript.read_text(encoding="utf-8"), "manual transcript\n")
            self.assertEqual(corrections.read_text(encoding="utf-8"), "manual corrections\n")
            self.assertEqual(
                {path.name for path in output.iterdir()},
                {"SOURCE_TRANSCRIPT.md", "TERM_CORRECTIONS.md"},
            )

    def test_write_artifacts_cleans_staging_when_the_third_write_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            output = root / "run"
            real_write_text = Path.write_text
            write_count = 0

            def fail_third_write(path, content, *args, **kwargs):
                nonlocal write_count
                write_count += 1
                if write_count == 3:
                    raise OSError("third artifact write failed")
                return real_write_text(path, content, *args, **kwargs)

            with patch.object(Path, "write_text", autospec=True, side_effect=fail_third_write):
                with self.assertRaisesRegex(OSError, "third artifact write failed"):
                    write_artifacts(
                        output,
                        source,
                        "small",
                        1.0,
                        [],
                        {"_source_sha256": hashlib.sha256(b"source").hexdigest()},
                    )

            self.assertFalse(output.exists())
            self.assertEqual([path.name for path in root.iterdir()], ["source.mp4"])

    def test_write_artifacts_rejects_a_source_that_changed_after_verification(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.mp4"
            source.write_bytes(b"original source")
            verified_hash = sha256_file(source)
            source.write_bytes(b"changed source")
            output = root / "run"

            with self.assertRaisesRegex(RuntimeError, "source changed"):
                write_artifacts(
                    output,
                    source,
                    "small",
                    1.0,
                    [],
                    {"_source_sha256": verified_hash},
                )

            self.assertFalse(output.exists())

    def test_main_returns_two_after_writing_artifacts_when_qa_fails(self) -> None:
        segments = [
            {
                "id": 0,
                "start": 0.0,
                "end": 3.0,
                "text": "short",
                "avg_logprob": 0.0,
                "no_speech_prob": 0.0,
                "words": [],
            }
        ]
        metadata = {"actual_device": "cpu"}
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.mp4"
            source.write_bytes(b"video")
            output = root / "output"
            with (
                patch("shehunshu_video_ingest.probe_duration", return_value=30.0),
                patch("shehunshu_video_ingest.transcribe", return_value=(segments, metadata)),
            ):
                exit_code = main(["--input", str(source), "--output", str(output)])

            self.assertEqual(exit_code, 2)
            self.assertEqual(len(list(output.iterdir())), 7)
            self.assertIn("passed: false", (output / "ASR_QA.md").read_text(encoding="utf-8"))

    def test_main_raises_file_not_found_before_starting_ingestion(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing.mp4"

            with self.assertRaises(FileNotFoundError):
                main(["--input", str(missing), "--output", str(Path(temp_dir) / "run")])

    def test_main_rejects_a_source_changed_during_transcription_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            output = root / "run"
            with (
                patch("shehunshu_video_ingest.probe_duration", return_value=1.0),
                patch("shehunshu_video_ingest.transcribe", return_value=([], {})),
                patch(
                    "shehunshu_video_ingest.sha256_file",
                    side_effect=["before-transcription", "after-transcription"],
                ),
            ):
                with self.assertRaisesRegex(RuntimeError, "source changed"):
                    main(["--input", str(source), "--output", str(output)])

            self.assertFalse(output.exists())

    def test_main_checks_git_output_privacy_before_transcription(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            transcribe_mock = unittest.mock.Mock()
            with (
                patch(
                    "shehunshu_video_ingest.ensure_output_is_private",
                    side_effect=RuntimeError("output is not ignored"),
                ),
                patch("shehunshu_video_ingest.transcribe", transcribe_mock),
            ):
                with self.assertRaisesRegex(RuntimeError, "not ignored"):
                    main(
                        [
                            "--input",
                            str(source),
                            "--output",
                            str(root / "unsafe-output"),
                        ]
                    )

            transcribe_mock.assert_not_called()

    def test_transcribe_uses_cached_models_unless_download_is_explicit(self) -> None:
        download_calls = []
        initializations = []
        info = types.SimpleNamespace(language="zh", language_probability=1.0)

        def download_model(model_name, *, local_files_only):
            download_calls.append((model_name, local_files_only))
            return "resolved-snapshot"

        class FakeWhisperModel:
            def __init__(
                self, model_name, device, compute_type, *, local_files_only
            ):
                initializations.append((model_name, local_files_only))

            def transcribe(self, source, **kwargs):
                return iter([]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 0,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: source,
            utils=types.SimpleNamespace(download_model=download_model),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            transcribe(Path("input.mp4"))
            transcribe(Path("input.mp4"), allow_model_download=True)

        self.assertEqual(download_calls, [("small", True), ("small", False)])
        self.assertEqual(
            initializations,
            [("resolved-snapshot", True), ("resolved-snapshot", True)],
        )

    def test_model_download_failure_does_not_enter_device_fallback(self) -> None:
        download_calls = []
        model_initializations = []
        info = types.SimpleNamespace(language="zh", language_probability=1.0)

        def fail_download(model_name, *, local_files_only):
            download_calls.append((model_name, local_files_only))
            raise ConnectionError("model registry unavailable")

        class FakeWhisperModel:
            def __init__(self, *args, **kwargs):
                model_initializations.append(kwargs["device"])

            def transcribe(self, source, **kwargs):
                return iter([]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: source,
            utils=types.SimpleNamespace(download_model=fail_download),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            with self.assertRaisesRegex(ConnectionError, "registry unavailable"):
                transcribe(Path("input.mp4"), allow_model_download=True)

        self.assertEqual(download_calls, [("small", False)])
        self.assertEqual(model_initializations, [])

    def test_local_model_directory_bypasses_model_resolution(self) -> None:
        model_initializations = []
        info = types.SimpleNamespace(language="zh", language_probability=1.0)

        class FakeWhisperModel:
            def __init__(
                self, model_name, device, compute_type, *, local_files_only
            ):
                model_initializations.append(
                    (model_name, device, compute_type, local_files_only)
                )

            def transcribe(self, source, **kwargs):
                return iter([]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 0,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: source,
            utils=types.SimpleNamespace(
                download_model=lambda *args, **kwargs: self.fail(
                    "local model directories must not be resolved or downloaded"
                )
            ),
            WhisperModel=FakeWhisperModel,
        )
        with tempfile.TemporaryDirectory() as model_dir, patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            transcribe(Path("input.mp4"), model_name=model_dir)

        self.assertEqual(
            model_initializations,
            [(model_dir, "cpu", "int8", True)],
        )

    def test_transcribe_decodes_bad_audio_once_before_initializing_a_device(self) -> None:
        decode_calls = []
        model_initializations = []

        def fail_decode(source):
            decode_calls.append(source)
            raise ValueError("invalid media")

        class FakeWhisperModel:
            def __init__(self, *args, **kwargs):
                model_initializations.append(kwargs["device"])

            def transcribe(self, source, **kwargs):
                return iter([]), types.SimpleNamespace(
                    language="en", language_probability=1.0
                )

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=fail_decode,
            tokenizer=types.SimpleNamespace(_LANGUAGE_CODES=("en", "zh")),
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            with self.assertRaisesRegex(ValueError, "invalid media"):
                transcribe(Path("broken.mp4"))

        self.assertEqual(decode_calls, ["broken.mp4"])
        self.assertEqual(model_initializations, [])

    def test_transcribe_rejects_an_invalid_language_before_decode_or_device_init(
        self,
    ) -> None:
        decode_calls = []
        model_initializations = []

        class FakeWhisperModel:
            def __init__(self, *args, **kwargs):
                model_initializations.append(kwargs["device"])

            def transcribe(self, source, **kwargs):
                raise ValueError("unsupported language")

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: decode_calls.append(source),
            tokenizer=types.SimpleNamespace(_LANGUAGE_CODES=("en", "zh")),
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            with self.assertRaisesRegex(ValueError, "Unsupported language 'klingon'"):
                transcribe(Path("input.mp4"), language="klingon")

        self.assertEqual(decode_calls, [])
        self.assertEqual(model_initializations, [])

    def test_transcribe_does_not_retry_cpu_for_value_errors(self) -> None:
        decoded_audio = object()
        decode_calls = []
        model_initializations = []

        class FakeWhisperModel:
            def __init__(self, *args, **kwargs):
                model_initializations.append(kwargs["device"])

            def transcribe(self, source, **kwargs):
                raise ValueError("invalid transcription parameter")

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: decode_calls.append(source) or decoded_audio,
            tokenizer=types.SimpleNamespace(_LANGUAGE_CODES=("en", "zh")),
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            with self.assertRaisesRegex(ValueError, "invalid transcription parameter"):
                transcribe(Path("input.mp4"), language="en")

        self.assertEqual(decode_calls, ["input.mp4"])
        self.assertEqual(model_initializations, ["cuda"])

    def test_transcribe_decodes_once_when_cuda_runtime_error_retries_cpu(self) -> None:
        decoded_audio = object()
        decode_calls = []
        model_initializations = []
        transcribe_sources = []
        info = types.SimpleNamespace(language="en", language_probability=1.0)

        class FakeWhisperModel:
            def __init__(self, *args, **kwargs):
                self.device = kwargs["device"]
                model_initializations.append(self.device)

            def transcribe(self, source, **kwargs):
                transcribe_sources.append(source)
                if self.device == "cuda":
                    raise RuntimeError("CUDA execution failed")
                return iter([]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: decode_calls.append(source) or decoded_audio,
            tokenizer=types.SimpleNamespace(_LANGUAGE_CODES=("en", "zh")),
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            segments, metadata = transcribe(Path("input.mp4"), language="en")

        self.assertEqual(segments, [])
        self.assertEqual(decode_calls, ["input.mp4"])
        self.assertEqual(model_initializations, ["cuda", "cpu"])
        self.assertEqual(transcribe_sources, [decoded_audio, decoded_audio])
        self.assertEqual(metadata["actual_device"], "cpu")

    def test_main_requires_an_explicit_flag_to_allow_model_downloads(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            with (
                patch("shehunshu_video_ingest.probe_duration", return_value=1.0),
                patch(
                    "shehunshu_video_ingest.transcribe",
                    return_value=([], {"actual_device": "cpu"}),
                ) as transcribe_mock,
                patch(
                    "shehunshu_video_ingest.write_artifacts",
                    return_value={"passed": True},
                ),
            ):
                default_exit = main(
                    ["--input", str(source), "--output", str(root / "default")]
                )
                allowed_exit = main(
                    [
                        "--input",
                        str(source),
                        "--output",
                        str(root / "allowed"),
                        "--allow-model-download",
                    ]
                )

        self.assertEqual((default_exit, allowed_exit), (0, 0))
        self.assertEqual(
            [call.kwargs["allow_model_download"] for call in transcribe_mock.call_args_list],
            [False, True],
        )

    def test_transcribe_explains_how_to_prepare_an_uncached_model(self) -> None:
        decode_calls = []
        initializations = []

        class LocalEntryNotFoundError(Exception):
            pass

        class FakeWhisperModel:
            def __init__(self, *args, **kwargs):
                initializations.append(kwargs["device"])

        def fail_download(model_name, *, local_files_only):
            raise LocalEntryNotFoundError("no cached snapshot")

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: decode_calls.append(source) or source,
            utils=types.SimpleNamespace(download_model=fail_download),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                r"not cached.*--allow-model-download.*local snapshot",
            ):
                transcribe(Path("input.mp4"), model_name="medium")

        self.assertEqual(decode_calls, [])
        self.assertEqual(initializations, [])

    def test_transcribe_retries_cpu_once_when_cuda_initialization_fails(self) -> None:
        model_initializations = []
        transcribe_calls = []
        word = types.SimpleNamespace(start=0.0, end=0.5, word="你好", probability=0.9)
        segment = types.SimpleNamespace(
            id=7,
            start=0.0,
            end=1.0,
            text="你好",
            avg_logprob=-0.1,
            no_speech_prob=0.02,
            words=[word],
        )
        info = types.SimpleNamespace(language="zh", language_probability=0.98)

        class FakeWhisperModel:
            def __init__(
                self, model_name, device, compute_type, *, local_files_only
            ):
                model_initializations.append((model_name, device, compute_type))
                if device == "cuda":
                    raise RuntimeError("CUDA initialization failed")

            def transcribe(self, source, **kwargs):
                transcribe_calls.append((source, kwargs))
                return iter([segment]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: source,
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            segments, metadata = transcribe(Path("input.mp4"), language="auto")

        self.assertEqual(
            model_initializations,
            [("small", "cuda", "int8_float16"), ("small", "cpu", "int8")],
        )
        self.assertEqual(
            transcribe_calls,
            [
                (
                    "input.mp4",
                    {
                        "language": None,
                        "vad_filter": True,
                        "word_timestamps": True,
                        "condition_on_previous_text": True,
                    },
                )
            ],
        )
        self.assertEqual(segments[0]["words"][0]["word"], "你好")
        self.assertEqual(metadata["requested_device"], "cuda")
        self.assertEqual(metadata["actual_device"], "cpu")
        self.assertEqual(metadata["compute_type"], "int8")
        self.assertEqual(metadata["fallback_reason"], "RuntimeError: CUDA initialization failed")
        self.assertEqual(metadata["detected_language"], "zh")
        self.assertEqual(metadata["language_probability"], 0.98)
        self.assertEqual(metadata["ctranslate2_version"], "4.fake")
        self.assertEqual(metadata["faster_whisper_version"], "1.fake")
        self.assertNotIn("versions", metadata)

    def test_transcribe_retries_cpu_once_when_cuda_generator_fails_late(self) -> None:
        model_initializations = []
        transcribe_devices = []
        segment = types.SimpleNamespace(
            id=1,
            start=0.0,
            end=1.0,
            text="complete cpu result",
            avg_logprob=-0.1,
            no_speech_prob=0.01,
            words=[],
        )
        info = types.SimpleNamespace(language="en", language_probability=0.9)

        class FakeWhisperModel:
            def __init__(
                self, model_name, device, compute_type, *, local_files_only
            ):
                self.device = device
                model_initializations.append((device, compute_type))

            def transcribe(self, source, **kwargs):
                transcribe_devices.append(self.device)
                if self.device == "cuda":
                    def delayed_failure():
                        yield segment
                        raise RuntimeError("CUDA failed during iteration")

                    return delayed_failure(), info
                return iter([segment]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: source,
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            segments, metadata = transcribe(Path("input.mp4"))

        self.assertEqual(
            model_initializations,
            [("cuda", "int8_float16"), ("cpu", "int8")],
        )
        self.assertEqual(transcribe_devices, ["cuda", "cpu"])
        self.assertEqual([item["text"] for item in segments], ["complete cpu result"])
        self.assertEqual(metadata["actual_device"], "cpu")
        self.assertEqual(
            metadata["fallback_reason"],
            "RuntimeError: CUDA failed during iteration",
        )

    def test_transcribe_does_not_retry_cpu_for_segment_serialization_errors(self) -> None:
        model_initializations = []
        info = types.SimpleNamespace(language="zh", language_probability=1.0)
        malformed_segment = types.SimpleNamespace(
            start=0.0,
            end=1.0,
            text="missing id",
            avg_logprob=-0.1,
            no_speech_prob=0.0,
            words=[],
        )

        class FakeWhisperModel:
            def __init__(self, model_name, device, compute_type, **kwargs):
                model_initializations.append(device)

            def transcribe(self, source, **kwargs):
                return iter([malformed_segment]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 1,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: source,
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        with patch.dict(
            sys.modules,
            {"ctranslate2": fake_ctranslate2, "faster_whisper": fake_faster_whisper},
        ):
            with self.assertRaises(AttributeError):
                transcribe(Path("input.mp4"))

        self.assertEqual(model_initializations, ["cuda"])

    def test_transcribe_rejects_a_missing_cuda_runtime_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing-cuda-runtime"
            original_path = os.environ.get("PATH")
            try:
                with self.assertRaises(NotADirectoryError):
                    transcribe(Path("input.mp4"), cuda_runtime=str(missing))
            finally:
                observed_path = os.environ.get("PATH")
                if original_path is None:
                    os.environ.pop("PATH", None)
                else:
                    os.environ["PATH"] = original_path

        self.assertEqual(observed_path, original_path)

    def test_transcribe_restores_path_when_add_dll_directory_fails(self) -> None:
        with tempfile.TemporaryDirectory() as cuda_runtime:
            original_path = os.environ.get("PATH")
            try:
                with patch(
                    "shehunshu_video_ingest.os.add_dll_directory",
                    create=True,
                    side_effect=OSError("DLL registration failed"),
                ):
                    with self.assertRaisesRegex(OSError, "DLL registration failed"):
                        transcribe(Path("input.mp4"), cuda_runtime=cuda_runtime)
            finally:
                observed_path = os.environ.get("PATH")
                if original_path is None:
                    os.environ.pop("PATH", None)
                else:
                    os.environ["PATH"] = original_path

        self.assertEqual(observed_path, original_path)

    def test_transcribe_closes_the_cuda_runtime_dll_handle(self) -> None:
        info = types.SimpleNamespace(language="en", language_probability=1.0)

        class FakeWhisperModel:
            def __init__(
                self, model_name, device, compute_type, *, local_files_only
            ):
                pass

            def transcribe(self, source, **kwargs):
                return iter([]), info

        fake_ctranslate2 = types.SimpleNamespace(
            __version__="4.fake",
            get_cuda_device_count=lambda: 0,
        )
        fake_faster_whisper = types.SimpleNamespace(
            __version__="1.fake",
            decode_audio=lambda source: source,
            utils=types.SimpleNamespace(
                download_model=lambda model_name, **kwargs: model_name
            ),
            WhisperModel=FakeWhisperModel,
        )
        dll_handle = unittest.mock.Mock()
        original_path = os.environ.get("PATH")
        with tempfile.TemporaryDirectory() as cuda_runtime:
            with (
                patch.dict(
                    sys.modules,
                    {
                        "ctranslate2": fake_ctranslate2,
                        "faster_whisper": fake_faster_whisper,
                    },
                ),
                patch(
                    "shehunshu_video_ingest.os.add_dll_directory",
                    create=True,
                    return_value=dll_handle,
                ),
            ):
                transcribe(Path("input.mp4"), cuda_runtime=cuda_runtime)

        dll_handle.close.assert_called_once_with()
        self.assertEqual(os.environ.get("PATH"), original_path)


if __name__ == "__main__":
    unittest.main()
