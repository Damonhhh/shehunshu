# Shehunshu

Shehunshu is a Codex skill for distilling long-form sources. It preserves source evidence first, then turns videos, articles, books, or document sets into reusable knowledge. It generates a tested skill pack only when the user explicitly asks for one.

[中文](README.md)

## What it does

Most long-content tools stop at a summary. Shehunshu also keeps each important claim traceable to a page, paragraph, section, or timestamp, and it separates knowledge delivery from skill delivery. A later user can inspect the evidence instead of trusting an orphaned conclusion.

This is not a personality-cloning or style-imitation tool. Requests to reproduce a person's voice, persona, or writing style belong in a dedicated style workflow.

The project takes methodological inspiration from `kangarooking/cangjie-skill`: whole-source reading, five extraction lenses, three verification passes, RIA++ construction, note relations, and trigger stress tests. This implementation targets Codex and adds video evidence packets, two state layers, an optional Common Brain adapter, and public-repository privacy gates. See [NOTICE](NOTICE) for the exact scope.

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

Common Brain support is optional. Without Obsidian, a writer, or a validator, Shehunshu still writes ordinary local artifacts. Read the [Common Brain adapter](docs/common-brain-adapter.md) for integration details and [architecture](docs/architecture.md) for state and evidence boundaries.

## Privacy

Do not publish source videos, private subtitles, screenshots, real profiles, credentials, or machine-specific absolute paths. The video script checks Git output boundaries. Before release, run:

```powershell
.\scripts\validate_public_repo.ps1
```

This gate requires neither CUDA nor Common Brain. It runs unit tests, skill validation, generated-skill fixture checks, and the privacy scan.

The generated-skill trigger gate consumes an offline evaluation record. Run every positive, negative, edge, and sibling-confusion prompt with an isolated agent, then record the evaluator, timestamp, and outcome. The validator checks that record and its thresholds; it does not run or fabricate the model evaluation.

## Contributing

Add a failing test before implementing a behavioral change. Public examples must be original or clearly licensed. A pull request should pass `validate_public_repo.ps1` and explain whether new routes, evidence fields, or state transitions change existing outputs.

License: [MIT](LICENSE).
