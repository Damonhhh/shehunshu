# Video ingestion

## GPU-first command

```powershell
$profile = Get-Content profile.json -Raw -Encoding utf8 | ConvertFrom-Json
$inputVideo = Join-Path $HOME "Videos\input.mp4"
$evidenceDirectory = Join-Path $HOME "shehunshu-output\evidence"
$ingestArgs = @(
  "--input"
  $inputVideo
  "--output"
  $evidenceDirectory
  "--model"
  [string]$profile.model
  "--ffprobe"
  [string]$profile.ffprobe
  "--language"
  "zh"
)
if (-not [string]::IsNullOrWhiteSpace([string]$profile.cuda_runtime)) {
  $ingestArgs += @("--cuda-runtime", [string]$profile.cuda_runtime)
}
& ([string]$profile.asr_python) -X utf8 scripts/shehunshu_video_ingest.py @ingestArgs
```

脚本优先使用 CUDA 和 `int8_float16`，不可用或初始化失败时回退 CPU `int8`。模型、ffmpeg、ffprobe、ASR Python 与 CUDA runtime 均从本地 profile 读取。

默认只使用本机已缓存的模型，不会静默联网。首次准备内置模型别名时，在执行命令前用 `$ingestArgs += "--allow-model-download"` 显式允许下载；下载完成后移除该行。优先从 `small` 开始，或把 `--model` 指向已经准备好的本地 snapshot 目录。

## Seven artifacts

一次成功摄取生成七项证据：`RUN_MANIFEST.json`、`asr_raw.jsonl`、`asr_raw.srt`、`SOURCE_TRANSCRIPT_RAW.md`、`SOURCE_TRANSCRIPT.md`、`ASR_QA.md`、`TERM_CORRECTIONS.md`。`asr_raw.*` 与 `SOURCE_TRANSCRIPT_RAW.md` 是不可变原始证据，术语校订只写入 `SOURCE_TRANSCRIPT.md` 和 `TERM_CORRECTIONS.md`。

## QA and review

QA 检查覆盖率、首尾缺口、中段长缺口、空文本和时间轴异常。证据已落盘但 QA 不通过时进程退出码为 `2`，供调用者区分“摄取失败”和“需要人工复核”。专有名词、人名、产品名必须人工校订；不得改写原始转录来掩盖识别错误。

## Privacy gate

输出目录在写入前接受 Git 边界检查。不得把证据目录放进公共仓库、已跟踪目录或将被提交的位置。发布前只复制经过 publication check 的派生内容，原视频、字幕、截图和真实 profile 留在本地。
