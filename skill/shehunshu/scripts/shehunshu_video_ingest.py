from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EVIDENCE_ARTIFACT_NAMES = (
    "RUN_MANIFEST.json",
    "asr_raw.jsonl",
    "asr_raw.srt",
    "SOURCE_TRANSCRIPT_RAW.md",
    "SOURCE_TRANSCRIPT.md",
    "ASR_QA.md",
    "TERM_CORRECTIONS.md",
)


class ModelNotCachedError(RuntimeError):
    """Raised when offline ingestion needs a model that is not cached."""


def _staging_path(output: Path) -> Path:
    return output.parent / f".{output.name}.shehunshu-staging.tmp"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def probe_duration(ffprobe: str, input_path: Path) -> float:
    completed = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(input_path),
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return float(json.loads(completed.stdout)["format"]["duration"])


def choose_device(cuda_device_count: int) -> tuple[str, str]:
    if cuda_device_count > 0:
        return "cuda", "int8_float16"
    return "cpu", "int8"


def format_srt_time(seconds: float) -> str:
    total_milliseconds = max(0, int(round(seconds * 1000)))
    hours, remainder = divmod(total_milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{milliseconds:03d}"


def qa_segments(segments: list[dict[str, Any]], duration: float) -> dict[str, Any]:
    ordered = sorted(segments, key=lambda segment: float(segment["start"]))
    intervals = []
    if duration > 0:
        for segment in ordered:
            start = max(0.0, min(duration, float(segment["start"])))
            end = max(0.0, min(duration, float(segment["end"])))
            if end > start:
                intervals.append((start, end))

    merged_intervals: list[list[float]] = []
    for start, end in intervals:
        if merged_intervals and start <= merged_intervals[-1][1]:
            merged_intervals[-1][1] = max(merged_intervals[-1][1], end)
        else:
            merged_intervals.append([start, end])

    long_gaps: list[dict[str, float]] = []
    previous_end = 0.0
    for start, end in merged_intervals:
        gap = start - previous_end
        if gap >= 15.0:
            long_gaps.append(
                {"start": previous_end, "end": start, "seconds": round(gap, 4)}
            )
        previous_end = end
    tail_gap = duration - previous_end
    if tail_gap >= 15.0:
        long_gaps.append(
            {"start": previous_end, "end": duration, "seconds": round(tail_gap, 4)}
        )

    positive_duration = sum(end - start for start, end in merged_intervals)
    coverage_ratio = (
        round(min(1.0, positive_duration / duration), 4) if duration > 0 else 0.0
    )
    low_confidence_count = sum(
        float(segment.get("avg_logprob", 0.0)) < -1.0 for segment in ordered
    )
    high_no_speech_count = sum(
        float(segment.get("no_speech_prob", 0.0)) > 0.6 for segment in ordered
    )
    return {
        "passed": not long_gaps and coverage_ratio >= 0.7,
        "coverage_ratio": coverage_ratio,
        "long_gaps": long_gaps,
        "low_confidence_count": low_confidence_count,
        "high_no_speech_count": high_no_speech_count,
    }


def _render_srt(segments: list[dict[str, Any]]) -> str:
    entries = []
    for index, segment in enumerate(segments, start=1):
        entries.append(
            f"{index}\n"
            f"{format_srt_time(float(segment['start']))} --> "
            f"{format_srt_time(float(segment['end']))}\n"
            f"{str(segment.get('text', '')).strip()}\n"
        )
    return "\n".join(entries)


def _render_raw_transcript(segments: list[dict[str, Any]]) -> str:
    lines = ["# Source Transcript (Raw)", ""]
    for segment in segments:
        timestamp = format_srt_time(float(segment["start"]))
        lines.append(f"[{timestamp}] {str(segment.get('text', '')).strip()}")
    return "\n".join(lines) + "\n"


def _render_qa(qa: dict[str, Any]) -> str:
    return (
        "# ASR QA\n\n"
        f"- passed: {str(bool(qa['passed'])).lower()}\n"
        f"- coverage_ratio: {qa['coverage_ratio']}\n"
        f"- low_confidence_count: {qa['low_confidence_count']}\n"
        f"- high_no_speech_count: {qa['high_no_speech_count']}\n"
        f"- long gaps: {json.dumps(qa['long_gaps'], ensure_ascii=False)}\n"
    )


def write_artifacts(
    output: Path,
    input_path: Path,
    model_name: str,
    duration: float,
    segments: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_metadata = dict(metadata)
    try:
        verified_source_sha256 = manifest_metadata.pop("_source_sha256")
    except KeyError as error:
        raise ValueError("metadata is missing verified source hash") from error
    if sha256_file(input_path) != verified_source_sha256:
        raise RuntimeError("source changed after fingerprint verification")
    manifest = {
        "source": str(input_path.resolve()),
        "source_sha256": verified_source_sha256,
        "duration_seconds": duration,
        "model": model_name,
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        **manifest_metadata,
    }
    qa = qa_segments(segments, duration)
    raw_transcript = _render_raw_transcript(segments)
    corrected_transcript = (
        "# Source Transcript (Corrected)\n\n"
        "- status: not-yet-manually-corrected\n\n"
        + raw_transcript
    )
    template = (
        Path(__file__).resolve().parents[1]
        / "assets"
        / "templates"
        / "term-corrections.md"
    ).read_text(encoding="utf-8")
    contents = {
        "RUN_MANIFEST.json": json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        "asr_raw.jsonl": "".join(
            json.dumps(segment, ensure_ascii=False) + "\n" for segment in segments
        ),
        "asr_raw.srt": _render_srt(segments),
        "SOURCE_TRANSCRIPT_RAW.md": raw_transcript,
        "SOURCE_TRANSCRIPT.md": corrected_transcript,
        "ASR_QA.md": _render_qa(qa),
        "TERM_CORRECTIONS.md": template,
    }
    staging = _staging_path(output)
    staging.mkdir()
    try:
        for name, content in contents.items():
            path = staging / name
            path.write_text(content, encoding="utf-8", newline="\n")
        staging.rename(output)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return qa


def transcribe(
    source: Path,
    model_name: str = "small",
    language: str = "auto",
    cuda_runtime: str = "",
    allow_model_download: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    old_path = os.environ.get("PATH")
    dll_directory = None
    try:
        if cuda_runtime:
            runtime_path = Path(cuda_runtime)
            if not runtime_path.is_dir():
                raise NotADirectoryError(cuda_runtime)
            os.environ["PATH"] = cuda_runtime + os.pathsep + (old_path or "")
            add_dll_directory = getattr(os, "add_dll_directory", None)
            if add_dll_directory is not None:
                dll_directory = add_dll_directory(cuda_runtime)

        import ctranslate2
        import faster_whisper

        if (
            language != "auto"
            and language not in faster_whisper.tokenizer._LANGUAGE_CODES
        ):
            raise ValueError(
                f"Unsupported language '{language}'. Expected 'auto' or a "
                "faster-whisper 1.2.1 language code."
            )

        model_path = Path(model_name)
        if model_path.is_dir():
            resolved_model = str(model_path)
        else:
            try:
                resolved_model = faster_whisper.utils.download_model(
                    model_name,
                    local_files_only=not allow_model_download,
                )
            except Exception as error:
                if (
                    not allow_model_download
                    and type(error).__name__ == "LocalEntryNotFoundError"
                ):
                    raise ModelNotCachedError(
                        f"Model '{model_name}' is not cached. Re-run once with "
                        "--allow-model-download to download it, or pass --model "
                        "<local snapshot directory>."
                    ) from error
                raise

        decoded_audio = faster_whisper.decode_audio(str(source))

        requested_device, requested_compute_type = choose_device(
            ctranslate2.get_cuda_device_count()
        )

        def run_device_attempt(
            device: str,
            compute: str,
        ) -> tuple[list[Any], Any]:
            whisper_model = faster_whisper.WhisperModel(
                resolved_model,
                device=device,
                compute_type=compute,
                local_files_only=True,
            )
            segment_iterator, attempt_info = whisper_model.transcribe(
                decoded_audio,
                language=None if language == "auto" else language,
                vad_filter=True,
                word_timestamps=True,
                condition_on_previous_text=True,
            )
            return list(segment_iterator), attempt_info

        actual_device = requested_device
        compute_type = requested_compute_type
        fallback_reason = None
        if requested_device == "cuda":
            try:
                raw_segments, info = run_device_attempt("cuda", "int8_float16")
            except (RuntimeError, OSError) as error:
                fallback_reason = f"{type(error).__name__}: {error}"
                actual_device, compute_type = "cpu", "int8"
                raw_segments, info = run_device_attempt(actual_device, compute_type)
        else:
            raw_segments, info = run_device_attempt(actual_device, compute_type)

        serialized_segments = [
            {
                "id": segment.id,
                "start": segment.start,
                "end": segment.end,
                "text": segment.text,
                "avg_logprob": segment.avg_logprob,
                "no_speech_prob": segment.no_speech_prob,
                "words": [
                    {
                        "start": word.start,
                        "end": word.end,
                        "word": word.word,
                        "probability": word.probability,
                    }
                    for word in (segment.words or [])
                ],
            }
            for segment in raw_segments
        ]
        metadata = {
            "requested_device": requested_device,
            "actual_device": actual_device,
            "compute_type": compute_type,
            "fallback_reason": fallback_reason,
            "detected_language": info.language,
            "language_probability": info.language_probability,
            "ctranslate2_version": ctranslate2.__version__,
            "faster_whisper_version": faster_whisper.__version__,
        }
        return serialized_segments, metadata
    finally:
        try:
            if dll_directory is not None:
                dll_directory.close()
        finally:
            if cuda_runtime:
                if old_path is None:
                    os.environ.pop("PATH", None)
                else:
                    os.environ["PATH"] = old_path


def ensure_output_is_private(output: Path) -> None:
    resolved_output = output.resolve()
    anchor = resolved_output
    while not anchor.exists() and anchor != anchor.parent:
        anchor = anchor.parent
    try:
        worktree = subprocess.run(
            ["git", "-C", str(anchor), "rev-parse", "--show-toplevel"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError:
        return
    if worktree.returncode != 0:
        return

    worktree_root = Path(worktree.stdout.strip()).resolve()
    try:
        relative_output = resolved_output.relative_to(worktree_root)
    except ValueError:
        return
    staging = _staging_path(resolved_output)
    protected_paths = [
        *(resolved_output / name for name in EVIDENCE_ARTIFACT_NAMES),
        staging,
        *(staging / name for name in EVIDENCE_ARTIFACT_NAMES),
    ]
    for protected_path in protected_paths:
        candidate = str(protected_path.relative_to(worktree_root))
        try:
            ignored = subprocess.run(
                [
                    "git",
                    "-C",
                    str(worktree_root),
                    "check-ignore",
                    "--quiet",
                    "--no-index",
                    "--",
                    candidate,
                ],
                check=False,
            )
        except FileNotFoundError:
            return
        if ignored.returncode != 0:
            raise RuntimeError(
                "output path is inside a Git worktree and is not ignored: "
                f"{protected_path}"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GPU-first video evidence ingestion")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model", default="small")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--language", default="auto")
    parser.add_argument("--cuda-runtime", default="")
    parser.add_argument("--allow-model-download", action="store_true")
    args = parser.parse_args(argv)

    source = Path(args.input)
    if not source.exists():
        raise FileNotFoundError(source)
    output = Path(args.output)
    ensure_output_is_private(output)
    source_sha256_before = sha256_file(source)
    duration = probe_duration(args.ffprobe, source)
    segments, metadata = transcribe(
        source,
        model_name=args.model,
        language=args.language,
        cuda_runtime=args.cuda_runtime,
        allow_model_download=args.allow_model_download,
    )
    source_sha256_after = sha256_file(source)
    if source_sha256_after != source_sha256_before:
        raise RuntimeError("source changed during transcription")
    metadata = {**metadata, "_source_sha256": source_sha256_before}
    qa = write_artifacts(output, source, args.model, duration, segments, metadata)
    return 0 if qa["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
