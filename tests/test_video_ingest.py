import sys
import tempfile
import types
import unittest
import hashlib
import json
from pathlib import Path
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skill" / "shehunshu" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from shehunshu_video_ingest import (
    choose_device,
    format_srt_time,
    main,
    probe_duration,
    qa_segments,
    sha256_file,
    transcribe,
    write_artifacts,
)


class VideoIngestPureFunctionTests(unittest.TestCase):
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
            def __init__(self, model_name, device, compute_type):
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


if __name__ == "__main__":
    unittest.main()
