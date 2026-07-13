# Common Brain adapter

Common Brain 接入是可选能力。摄魂术不要求用户安装 Obsidian，也不要求公开仓库能访问任何个人知识库。当前 v0.1 提供的是 adapter 契约和配置槽位，尚未内置真正执行 writer 与 validator 的运行时代码；用户向说明见 [Obsidian 接入状态](obsidian.md)。

## Profile 字段

本机 profile 可以配置：

- `common_brain_root`：知识库根目录或禁用标记；
- `asset_writer`：唯一允许创建、更新 card 的脚本或命令；
- `common_brain_validator`：写入后运行的结构校验器。

profile 还保存临时目录、媒体工具、ASR、模型和 Codex skills 根目录。它包含本机路径，必须留在 Git 之外。公开仓库只提供不含私人信息的示例结构。

## Writer-only 边界

摄魂术准备 identity、来源关系和派生内容，然后把它们交给 `asset_writer`。技能不直接拼接 Markdown 页面、不猜测索引位置，也不绕过 writer 更新 Dashboard。writer 失败时，本地产物仍然保留，Common Brain state 不前进。

## 生命周期边界

adapter 使用 `raw_input -> identified -> distilled -> invoked -> archived`。`distilled` 表示资产已经形成；`invoked` 需要一次具体项目调用记录。下载、生成、验证或安装技能都不等于调用。

本地 pipeline state 属于当前处理任务。Common Brain lifecycle 属于长期资产。两者通过稳定的 asset id、source id 和 fingerprint 关联，不能共用一个状态字段。

## 没有 Obsidian 时

把三个 Common Brain 字段设为本机禁用值，选择输出目录后照常运行。knowledge、skill、both 和 archive route 都能生成文件；省略的只是 card 写入和 vault 校验。公开验证脚本也不会访问 Common Brain。
