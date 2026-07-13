---
name: shehunshu
description: 蒸馏长视频、文章、书籍或资料包，将其路由为可复用知识资产，或在用户明确要求“做成 skill / 生成技能包”时生成并测试 Codex skill pack。Use when asked to distill long-form sources into reusable knowledge or an explicitly requested tested skill pack. Do not use for personality cloning, persona extraction, voice imitation, or writing-style imitation.
---

# 摄魂术

## Mission

把长内容变成可回查、可复用、可继续加工的资产。先保留来源证据，再完成全源理解、抽取、路由和验证。知识交付与技能交付分别记账；不得用漂亮摘要代替 locator、原始证据或测试结果。

## Default route

默认 route 是 `knowledge`。用户只说“蒸馏”“整理”“提炼”“沉淀”时，不生成技能。

- `knowledge`：可复用知识资产。
- `skill`：仅在用户明确说“做成 skill”“生成技能包”“generate a skill pack”时使用。
- `both`：用户明确要求知识资产和技能包。
- `archive`：只保存证据和索引。

人物画像、人格复制、语气或写作风格模仿不在本技能范围。不要把“吸魂术”式人物模仿请求路由到这里。完整判断见 [routes-and-common-brain.md](references/routes-and-common-brain.md)。

## Workflow: 摄魂

1. 读取来源 metadata、许可和缺失上下文。
2. 为文件生成 fingerprint，记录 acquisition 信息。
3. 视频使用 [shehunshu_video_ingest.py](scripts/shehunshu_video_ingest.py)，按 [video-ingestion.md](references/video-ingestion.md) 生成七件证据；原始转录不可覆盖。
4. 用 [source-packet.md](assets/templates/source-packet.md) 记录阅读覆盖、backend、raw artifacts 和 publication checks。

## Workflow: 辨魂

按 Adler 的结构、解释、批评、应用完成全源理解，使用 [analysis.md](assets/templates/analysis.md)。再按 [extractors.md](references/extractors.md) 的五路分类：framework、principle 可进入技能验证；case、counter-example、glossary 默认只做 supporting evidence。

每条抽取保留 source id、精确 locator、短引文和 chunk id。缺少阅读证据时先补读，不从摘要直接推演全源结论。

## Workflow: 归魂

选择 `knowledge`、`skill`、`both` 或 `archive`。Common Brain 是可选 adapter；存在时只通过配置的 writer 创建 card。读取 [routes-and-common-brain.md](references/routes-and-common-brain.md) 确认 identity 与生命周期。

使用 [shehunshu_pipeline_state.py](scripts/shehunshu_pipeline_state.py) 维护本地管线状态，使用 [shehunshu_profile.py](scripts/shehunshu_profile.py) 合并示例 profile 与本机 profile。不要从安装状态推断 Common Brain 已被调用。

## Workflow: 炼魂

`knowledge` route 交付带来源、结论、边界、关系和下一步用途的知识摘要。

`skill` route 执行 [skill-pack-ria-tv.md](references/skill-pack-ria-tv.md)：V1 跨上下文、V2 预测力、V3 独占性必须全过，再按 R / I / A1 / A2 / E / B 构造。以 [generated-skill.md](assets/templates/generated-skill.md) 为模板；frontmatter 只保留 `name` 和 `description`，来源、标签、关系与审计留在正文。

处理第三方材料时遵守 [provenance.md](references/provenance.md)。不复制未获许可的原文、媒体、推广素材或私人内容。

## Workflow: 试魂

复制 [test-prompts.json](assets/templates/test-prompts.json) 并填写至少 3 个 positive、2 个 negative、1 个 edge、1 个 sibling-confusion。按 [testing.md](references/testing.md) 执行：negative 与 sibling 必须 100%，positive 目标 100%、最低 80%。

生成技能后运行 [validate_generated_skills.ps1](scripts/validate_generated_skills.ps1)。验证失败、测试不足或 sibling 混淆时不得安装；修订后重测，或降级到 `knowledge`。

## Workflow: 落魂

交付 source packet、analysis、route 产物、测试报告和 pipeline state。只发布通过 publication check 的派生材料。安装不等于调用，生成不等于验证，验证不等于发布。

## Hard gates

- 原始证据与校订稿分开；raw immutable。
- 缺来源 fingerprint、精确 locator 或阅读覆盖时，不进入炼魂。
- V1/V2/V3 任一未通过，不生成可安装 skill。
- negative 或 sibling 测试未达 100%，阻断发布。
- 输出目录涉及公共 Git 边界时，先通过隐私门禁。
- 缺关键上下文、许可不明或会暴露私人资料时，停下并询问用户。
- 不执行人格、角色、声音或写作风格模仿。

## Route-specific references

- 路由和 Common Brain：[routes-and-common-brain.md](references/routes-and-common-brain.md)
- RIA-TV++：[skill-pack-ria-tv.md](references/skill-pack-ria-tv.md)
- 抽取 schema：[extractors.md](references/extractors.md)
- 视频摄取：[video-ingestion.md](references/video-ingestion.md)
- 测试阈值：[testing.md](references/testing.md)
- 第三方材料边界：[provenance.md](references/provenance.md)
- 本地配置样例：[profile.example.json](profile.example.json)

## State boundary

本地 pipeline 描述一次处理工作的进度；Common Brain state 描述资产从 `raw_input` 到 `archived` 的生命周期。它们可以关联，但不能互相覆盖。`both` route 必须分别记录 knowledge delivery 和 skill delivery。没有 Common Brain、Obsidian 或 CUDA 时，核心流程仍可在本地运行。

## Delivery checklist

- [ ] route 与用户原话一致，泛化蒸馏没有误生成 skill。
- [ ] source packet 含 fingerprint、阅读证据、raw artifacts 与 publication checks。
- [ ] analysis 覆盖 Adler 四部分和五路抽取。
- [ ] 所有结论与候选可回到精确 locator。
- [ ] skill route 的 V1/V2/V3、RIA++、测试与 validator 已完成。
- [ ] private media、字幕、截图、真实 profile 和本机路径未进入公开产物。
- [ ] delivery state 与 Common Brain lifecycle 没有混写。
- [ ] 交付说明列出产物、限制和下一步。
