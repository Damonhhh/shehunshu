# Obsidian 接入状态

## 先说结论

摄魂术要连接 Obsidian，但当前公开版本尚未提供开箱即用的连接器。v0.1 已经定义 profile 槽位、writer-only 边界和双层状态；真正执行 vault 写入、校验、回滚和回执的官方 writer 排在 v0.2。

没有 Obsidian 时，四条 route 仍能把完整产物写到普通目录。接入知识库不会改变证据优先、原始材料不可覆盖和隐私隔离这些规则。

[English](obsidian.en.md)

## 目标链路

```mermaid
flowchart LR
    A["来源与本地证据"] --> B["摄魂术蒸馏产物"]
    B --> C["版本化 adapter request"]
    C --> D["显式配置的 asset_writer"]
    D --> E["Obsidian vault"]
    E --> F["validator"]
    F --> G["backflow receipt 与 lifecycle"]
```

writer 是唯一允许创建或更新知识卡的执行者。技能本体不猜测 vault 结构，不直接拼接 Dashboard，也不绕过 validator 推进长期状态。

## v0.1 已有的接口

本机 profile 保留三个字段：

- `common_brain_root`：目标知识库根目录或禁用标记；
- `asset_writer`：负责创建、更新卡片的外部命令；
- `common_brain_validator`：写入后执行的结构校验命令。

这些字段目前只是配置契约。公开包尚未读取并执行 `asset_writer` 或 validator，也没有内置 Obsidian plugin。把字段填进 profile 不等于已经完成接入。

## 为什么不直接写 Markdown

每个人的 vault 目录、frontmatter、索引和 Dashboard 都不同。让通用技能直接猜目录，短期省一步，长期会制造重复卡、坏链接和无法回滚的半成品。writer-only 边界把本地蒸馏和知识库写入隔开，也让第三方可以实现自己的 writer。

## 下一步

v0.2 将交付官方 writer CLI、dry-run、幂等 upsert、validator、原子写入、回滚和公开 fixture vault。详细完成标准见 [项目路线图](../ROADMAP.md)。
