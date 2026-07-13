# Shehunshu

Shehunshu is a Codex skill for distilling long-form sources. It preserves source evidence first, then turns videos, articles, books, or document sets into reusable knowledge. It generates a tested skill pack only when the user explicitly asks for one.

[中文](README.md)

![A long filmstrip passes through a precise distillation machine and becomes traceable knowledge cards while the author drinks tea outside it](docs/assets/shehunshu-hero-v2.png)

*Distill the source. Leave the author alone. No evidence receipt, no entry.*

[Quick start](#quick-start) · [Obsidian integration](docs/obsidian.en.md) · [Project roadmap](ROADMAP.en.md)

> **Obsidian status:** v0.1 defines a writer-only adapter contract and configuration slots, but does not yet ship a built-in connector. Core distillation works on its own; the official Obsidian writer is the top priority for v0.2.

## What localization means

Localization here is not a translated README or a set of Windows path changes. Shehunshu is rebuilt around the environment we actually use:

- **Codex-native invocation.** Materials become knowledge by default; a new skill is generated, tested, and released only when explicitly requested.
- **Windows-first local runtime.** Installation uses PowerShell and video ingestion uses local faster-whisper; available CUDA is preferred, with CPU fallback only for device errors.
- **Chinese long-content traceability.** Raw transcripts remain immutable, while terminology edits, correction records, and source locators stay separately reviewable.
- **A private-material boundary.** Videos, transcripts, and person profiles stay local; only derived material that passes the release gate may enter the public repository.
- **Obsidian/Common Brain is an optional backflow target.** v0.1 defines adapter contracts and profile slots only; it does not write to an Obsidian vault. The official writer is planned for v0.2.

## What it does

Most long-content tools stop at a summary. Shehunshu also keeps each important claim traceable to a page, paragraph, section, or timestamp, and it separates knowledge delivery from skill delivery. A later user can inspect the evidence instead of trusting an orphaned conclusion.

This is not a personality-cloning or style-imitation tool. Requests to reproduce a person's voice, persona, or writing style belong in a dedicated style workflow.

Shehunshu targets Codex with video evidence packets, four delivery routes, recoverable two-layer state, an optional knowledge-base adapter, and public-repository privacy gates.

## Install

Python 3.10+ and PowerShell are required. Clone the repository and run:

```powershell
.\scripts\install.ps1 `
  -RepoRoot (Get-Location).Path `
  -InstallRoot "$HOME\.codex\skills\shehunshu" `
  -ProfilePath "$HOME\.config\shehunshu\profile.json" `
  -TempRoot "$HOME\.cache\shehunshu" `
  -Ffmpeg "ffmpeg" `
  -Ffprobe "ffprobe" `
  -AsrPython "python" `
  -CudaRuntime "cuda-runtime" `
  -Model "small" `
  -CommonBrainRoot "disabled" `
  -AssetWriter "disabled" `
  -CommonBrainValidator "disabled"
```

The installer will not overwrite an existing target. After reviewing local changes, pass `-Force` to update; the previous directory is renamed to a sibling backup. Never commit the real profile.

Text distillation does not need a GPU. If you do not ingest video, the media and ASR settings can remain locally resolvable placeholders. For video ingestion, install the tested ASR backend first:

```powershell
python -m pip install -r requirements-video.txt
```

This installs `faster-whisper` and its runtime dependencies, but does not download a transcription model. Video ingestion tries CUDA with mixed int8/float16 compute first and falls back once to CPU int8. The default model is `small`, and ingestion only reads the local model cache unless you explicitly pass `--allow-model-download` for the first download. Remove that flag after preparation, or point `--model` at a local snapshot directory.

## Quick start

Ask Codex to use the skill:

```text
$shehunshu Distill this interview into reusable knowledge with precise source locators.
```

Be explicit when you want a skill:

```text
$shehunshu Turn this operating manual into a skill, generate trigger tests, and validate the package.
```

A generic “distill this” request produces knowledge. It does not silently create or install a skill.

## Four routes

| Route | Use it when | Main outputs |
| --- | --- | --- |
| `knowledge` | Default for distilling and organizing | Source packet, analysis, knowledge digest |
| `skill` | The user explicitly requests a skill | V1/V2/V3-verified and trigger-tested package |
| `both` | Both deliverables are explicitly requested | Separate knowledge and skill states |
| `archive` | Evidence should be preserved for later | Raw evidence, fingerprint, minimal index |

## Outputs

A complete run leaves a source packet, four-part Adler analysis, route output, test report, and pipeline state. Video ingestion adds a seven-file evidence set with media metadata, raw transcripts, a corrected transcript, terminology corrections, and QA. Corrected text never replaces the raw transcript.

Obsidian/Common Brain is a target integration, but v0.1 currently provides only the adapter contract and profile slots; it does not yet ship the writer that performs vault updates. Without Obsidian, a writer, or a validator, Shehunshu still writes ordinary local artifacts. Read the [Obsidian status](docs/obsidian.en.md) and the [roadmap](ROADMAP.en.md).

## Privacy

Do not publish source videos, private subtitles, screenshots, real profiles, credentials, or machine-specific absolute paths. The video script checks Git output boundaries. Before release, run:

```powershell
.\scripts\validate_public_repo.ps1
```

This gate requires neither CUDA nor Common Brain. It runs unit tests, skill validation, generated-skill fixture checks, and the privacy scan.

The generated-skill trigger gate consumes an offline evaluation record. Run every positive, negative, edge, and sibling-confusion prompt with an isolated agent, then record the evaluator, timestamp, and outcome. The validator checks that record and its thresholds; it does not run or fabricate the model evaluation.

## Contributing

Add a failing test before implementing a behavioral change. Public examples must be original or clearly licensed. A pull request should pass `validate_public_repo.ps1` and explain whether new routes, evidence fields, or state transitions change existing outputs. See the [project roadmap](ROADMAP.en.md) for current priorities.

License: [MIT](LICENSE).
