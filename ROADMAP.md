# 摄魂术路线图

路线图不承诺日期，只说明先后顺序和完成标准。核心流程会继续保持不依赖 Obsidian，模型下载始终需要显式允许。

[English](ROADMAP.en.md)

## 已交付：v0.1 基础层

- 视频、文章、书籍和资料包的证据优先蒸馏。
- `knowledge`、`skill`、`both`、`archive` 四条 route。
- 原始证据不可覆盖，视频七件套带 QA、SHA256 和来源定位。
- 本地 pipeline 与长期资产 lifecycle 分层记录。
- GPU 优先转录、显式模型下载、公开仓库隐私门禁和 Windows CI。
- Obsidian/Common Brain 的 profile 槽位与 writer-only 边界。

## 下一站：v0.2 Obsidian Bridge

这是当前最高优先级。目标不是让技能随便改 Markdown，而是交付一个可测试、可回滚的官方 writer。

计划交付：

- 版本化的 adapter request/response JSON 契约。
- 最小 canonical knowledge-card schema 与 `schema_version`，作为 writer、validator 和幂等更新的共同数据契约。
- 官方 `asset_writer` CLI，支持 `--dry-run`，只写显式指定的 vault。
- 稳定的 `asset_id` 与 `source_fingerprint`，重复运行必须幂等，不能制造重复卡片。
- 可配置的 frontmatter、附件目录、索引和反向链接更新策略。
- writer 成功后运行 validator；writer 或 validator 失败时保留本地产物，Common Brain lifecycle 不推进。
- 原子写入、失败回滚、结构化日志和不含私人正文的 backflow receipt。
- 公开 fixture vault，用于 Windows、macOS 和 Linux 的端到端测试；测试永远不访问真实知识库。

完成标准：同一来源连续处理两次只更新同一资产；中途失败不留下半张卡；没有通过 validator 就不改变长期状态。

## 后续：v0.3 审核与回流

- 校订稿 diff、术语审核队列和 locator 坏链检查。
- 扩展来源/派生/相关关系 schema，并提供 migration tooling。
- 冲突更新提示、去重策略、回滚记录和人工确认入口。
- 原始大文件只引用，不复制进 vault；派生内容通过 publication check 后再回流。

## 后续：v0.4 跨项目调用

- 根据 project context 查询、选择并调用已沉淀资产。
- 生成 invocation receipt，记录消费项目、具体产物、证据路径和时间。
- 只有真实改变下游产物的采用行为才能把 `distilled` 推进到 `invoked`。
- 支持反向链接、`last_invoked`、项目 allowlist 和可撤销的调用记录。

## 稳定版：v1.0

- 稳定 adapter/schema 契约和迁移承诺。
- 把 v0.2 的官方 writer 稳定为 reference writer，提供第三方 writer SDK、兼容矩阵和升级承诺。
- 完整的安全边界、故障恢复、性能基准和升级文档。

## 不做什么

- 不提取或复制作者人格、声音和写作风格。
- 不静默下载模型，不静默写入 vault。
- 不绕过 writer 直接猜目录、拼 Dashboard 或修改私人索引。
- 没有 invocation receipt 时，不把安装、测试或发布冒充为真实调用。
