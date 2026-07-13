# 摄魂术（Shehunshu）

摄魂术是一个给 Codex 使用的长内容蒸馏技能。它先保存来源证据，再把视频、文章、书籍或资料包整理成可复用知识；只有你明确要求“做成 skill”时，它才会生成并测试技能包。

[English](README.en.md)

![一条胶片长卷穿过精密蒸馏装置变成带来源线的知识卡，作者坐在机器外喝茶](docs/assets/shehunshu-hero-v2.png)

*抽的是内容，不是作者。没带来源票据的内容，过不了门禁。*

[快速开始](#快速开始) · [Obsidian 接入](docs/obsidian.md) · [项目路线图](ROADMAP.md)

> **Obsidian 接入状态：** v0.1 已经定义 writer-only adapter 契约和配置槽位，但公开仓库尚未内置连接器。核心蒸馏可独立运行；官方 Obsidian writer 是 v0.2 的最高优先级。

## 本地化意味着什么

这里的“本地化”不是把一套说明翻成中文，也不只是把路径改成 Windows 格式。摄魂术是按我们实际使用的环境重做的：

- **Codex 原生调用。** 默认把材料蒸馏成知识；只有明确提出时，才生成、测试和发布新的 skill。
- **Windows-first 本地运行。** 用 PowerShell 安装，以本机 faster-whisper 处理视频；检测到可用 CUDA 时优先使用 GPU，只有设备错误才回退 CPU。
- **面向中文长内容留痕。** 原始转录保持不可变，术语修订、纠错记录和来源定位单独保存，便于复核。
- **私有材料不越界。** 视频、转录和人物画像留在本地；只有派生且通过发布检查的内容才可以进入公开仓库。
- **Obsidian/Common Brain 是可选回流目标。** v0.1 只有 adapter 契约和 profile 槽位，不会直接写入 vault；官方 writer 将在 v0.2 交付。

## 它处理什么

很多长内容整理工具停在摘要。摄魂术多做两件事：结论要能回到原文位置；知识和技能走两条不同的交付链。这样以后调用某条结论时，还能查到它来自哪一页、哪一段或哪一个时间点。

它不做“吸魂术”式的人格提取，也不复制作者的声音、语气或写作风格。想模仿某个人怎么说话，请使用专门的风格工具。

摄魂术面向 Codex，提供视频证据包、四条交付 route、可恢复的双层状态、可选知识库 adapter 和公开仓库隐私门禁。

## 安装

需要 Python 3.10+ 和 PowerShell。将仓库克隆到本地后运行：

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

安装器不会覆盖已有目标。需要更新时先检查现有本地修改，再显式添加 `-Force`；旧目录会保存在同级备份中。真实 profile 不应提交到 Git。

如果不处理视频，ffmpeg、CUDA 和 ASR 参数可以先保留为本机可识别的占位命令；核心文本蒸馏不依赖 GPU。要处理视频，先安装经过测试的 ASR 后端：

```powershell
python -m pip install -r requirements-video.txt
```

这一步只安装 `faster-whisper` 及其运行依赖，不会下载转录模型。视频转录优先尝试 GPU，失败后回退一次 CPU `int8`。默认模型是 `small`，摄取脚本只读取本机缓存，不会静默联网。首次准备模型时显式传入 `--allow-model-download`，下载后移除；也可以让 `--model` 直接指向本地 snapshot 目录。

## 快速开始

在 Codex 中直接点名技能：

```text
$shehunshu 蒸馏这份访谈，保留来源定位，输出可复用知识卡。
```

要生成技能时说清楚：

```text
$shehunshu 把这份操作手册做成 skill，生成测试提示并验证技能包。
```

泛化的“蒸馏”默认只产出知识，不会悄悄安装技能。

## 四条 route

| Route | 什么时候用 | 主要交付 |
| --- | --- | --- |
| `knowledge` | 默认；整理、提炼、蒸馏 | 来源包、分析、知识摘要 |
| `skill` | 明确要求做成 skill | 经过 V1/V2/V3 和触发测试的技能包 |
| `both` | 明确同时需要知识和技能 | 两套独立交付与状态 |
| `archive` | 暂时只保留证据 | 原始证据、指纹和最小索引 |

## 产物

一次完整处理会留下 source packet、Adler 四层分析、route 产物、测试报告和 pipeline state。视频摄取另有七件证据，包括媒体信息、原始转录、校订稿、术语校订记录和 QA 报告。原始转录不会被校订稿覆盖。

Obsidian/Common Brain 是目标集成，但 v0.1 目前只有 adapter 契约和 profile 配置槽位，尚未内置真正执行写入的 writer。没有 Obsidian、writer 或 validator，摄魂术仍能把产物写到普通目录。当前边界见 [Obsidian 接入状态](docs/obsidian.md) 和 [Common Brain adapter](docs/common-brain-adapter.md)，实现计划见 [路线图](ROADMAP.md)。

## 隐私

不要把原视频、私人字幕、截图、真实 profile、凭证或本机绝对路径提交到公开仓库。视频脚本会检查输出目录是否落在 Git 边界内；发布前再运行：

```powershell
.\scripts\validate_public_repo.ps1
```

这个命令不需要 CUDA 或 Common Brain，会执行单元测试、技能校验、生成技能夹具校验和隐私扫描。

生成技能的 trigger gate 使用离线评估记录。先让隔离 Agent 实际运行 positive、negative、edge 和 sibling-confusion 提示，再填写 evaluator、时间与每项结果。校验脚本检查记录和阈值，不会替你运行或伪造模型评估。

## 贡献

提交改动前请先加失败测试，再实现行为。公开示例只能使用原创或许可明确的材料。PR 需要通过 `validate_public_repo.ps1`，并说明新增 route、证据字段或状态变化是否会影响现有产物。近期优先级见 [项目路线图](ROADMAP.md)。

许可证：[MIT](LICENSE)。
