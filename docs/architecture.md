# Architecture

摄魂术把一次长内容处理拆成六个阶段。每个阶段留下可检查的中间产物，失败后可以从最近的可靠状态继续。

## 六阶段

1. **摄魂**：登记来源、计算 fingerprint，保存不可变原始证据。
2. **辨魂**：完成 Adler 的结构、解释、批评和应用阅读，再做五路抽取。
3. **归魂**：选择 knowledge、skill、both 或 archive。
4. **炼魂**：写知识摘要，或完成 V1/V2/V3 后构造 RIA++ 技能。
5. **试魂**：运行 positive、negative、edge 和 sibling-confusion 测试。
6. **落魂**：交付产物，记录状态，只发布通过检查的派生内容。

## 两层状态

本地 pipeline state 记录当前任务执行到了哪里，例如摄取完成、等待人工校订或技能测试失败。Common Brain lifecycle 记录资产的长期位置：`raw_input -> identified -> distilled -> invoked -> archived`。

两层状态不能互相推断。技能安装完成，只说明本地包存在；只有它在具体项目中被调用并留下记录，Common Brain 才能进入 `invoked`。`both` route 也分别记录知识交付和技能交付，避免一个成功掩盖另一个失败。

## 证据包

source packet 是所有派生产物的入口。它保存 metadata、fingerprint、阅读覆盖、backend、raw artifacts、缺失上下文和 publication checks。抽取项继续携带 source id、locator、短引文和 chunk id。

视频摄取生成七项证据。原始 JSON 和 SRT 保持不变；人工只编辑校订稿，并把专有名词修改写进 correction log。QA 即使失败也保留已生成证据，并用退出码 `2` 标记“需要复核”。

## 本地化边界

摄魂术不是把一份通用流程换成中文或 Windows 路径，而是围绕实际运行方式设计：Codex 中默认沉淀知识、明确请求才生成 skill；Windows-first 的 PowerShell 与本机 ASR 环境；中文长内容的原始转录、术语修订和证据定位分离；以及私有素材不进入公开 Git 边界。

CUDA 可用时，视频摄取优先使用 GPU；设备初始化或运行错误才允许一次 CPU 回退。这里的“优先”不等于承诺每台机器都能使用 GPU，实际设备必须由 `RUN_MANIFEST.json` 的 `actual_device` 证明。

Obsidian/Common Brain 是可选回流目标，不是 v0.1 的内置运行时能力。v0.1 仅保留 adapter 契约和 profile 槽位；官方 writer、dry-run、幂等 upsert、validator 与回滚位于 v0.2 路线图。任何实现都必须经由配置的 writer，不能由 skill 直接编辑 vault 页面或索引。

## 可选 adapter

核心包不依赖 Common Brain。没有 Obsidian 时，route 产物写到普通目录，pipeline state 继续工作。v0.1 只定义 adapter 契约与 profile 槽位，尚未内置 writer；后续启用官方或第三方 adapter 时，只有 profile 中指定的 writer 可以创建 card，技能不直接编辑 vault 页面或索引。

详细字段见 [Common Brain adapter](common-brain-adapter.md)。
