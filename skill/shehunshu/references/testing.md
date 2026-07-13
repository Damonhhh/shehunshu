# Generated skill testing

每个技能包至少准备：

- 3 个 positive（`should_trigger`）
- 2 个 negative（`should_not_trigger`）
- 1 个 edge case
- 1 个 sibling-confusion

每项都要写 `expected_behavior`，不能只记录“触发/不触发”。negative 和 sibling-confusion 通过率必须为 100%。positive 目标为 100%，最低发布门槛为 80%；低于 80% 必须修订触发描述或降级为知识资产。edge case 需要明确预期的追问、拒绝或降级行为。

测试既检查触发，也检查不触发。人格复制、写作风格模仿和与 sibling skill 混淆都属于发布阻断项。

这是记录型离线门禁，不是脚本自己判断模型表现。先在隔离 Agent 中逐条运行提示，再把真实结果写回每项的 `passed`，并记录 `evaluator`、`evaluated_at`；edge 还要写 `boundary_reason`。不得预填或伪造通过记录。`validate_generated_skills.ps1` 只核对记录完整性和阈值，无法替代真实评估。
