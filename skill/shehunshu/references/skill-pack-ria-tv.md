# RIA-TV++ Skill Pack Route

## Adler whole-source understanding

先完成全源阅读，再抽取技能。依次记录结构、作者要解决的问题、关键术语、论证链、反例与可应用范围。禁止只靠摘要、目录或高亮片段生成技能候选。每块上游直接引文必须少于 150 个汉字，并带可回到原文的 locator。

## Five-lens extraction

用五路同时扫描来源：framework、principle、case、counter-example、glossary。framework 与 principle 可进入候选验证；case、counter-example、glossary 默认只做 supporting evidence，除非它们本身表达了可独立执行、可跨上下文检验的方法。

## Candidate versus supporting evidence

`skill_candidate` 是待证明的可调用方法；`supporting_evidence` 只负责解释、限制或反驳候选。证据必须通过 `bound_to` 绑定候选，不能靠相邻段落暗示关系。一个候选可以绑定多个来源和多个证据块。

## V1 cross-context verification

把候选放进至少两个不同上下文，检查操作步骤、完成标准和边界是否仍成立。用户捞回一个被降级的候选时，只重新执行尚未通过或受新证据影响的验证，不重做已经有可审计记录的步骤。

## V2 predictive-power verification

在执行前写出候选对结果、失败信号或下一步动作的可观察预测，再用案例或测试核对。不能产生可证伪预测的内容留在知识层。

## V3 exclusivity verification

检查候选是否只是现有技能、常识或相邻方法的改写。必须写清它独有的触发条件、关键动作或判断门槛。与 sibling skill 无法区分时降级。

V1、V2、V3 必须全部通过，候选才能进入 RIA++ 构造。

## RIA++ construction: R / I / A1 / A2 / E / B

- R（Role/Result）：技能负责的结果与调用者角色。
- I（Input）：必需输入、允许缺失项，以及每项的精确 locator。
- A1（Action）：最小可执行步骤和顺序。
- A2（Acceptance）：可执行、可检查的完成标准。
- E（Examples/Evidence）：正例、反例和证据绑定。
- B（Boundary）：不适用情形、停止条件、隐私与安全边界。

每个来源片段都要有精确 locator。A2 不能写“质量良好”一类主观句，必须让执行者能据此判定完成。B 必须明确相邻技能、人格模仿与风格复制等边界。

## Zettelkasten relations

在正文记录来源、派生、支持、反驳、相邻和替代关系。关系要带目标标识和一句理由；标签不替代关系。生成技能与知识摘要可以共享证据，但分别维护状态。

## User gates

在下列节点等待用户决定：缺少关键上下文；候选涉及敏感用途；需要发布原始材料；多个 route 会产生明显不同交付；用户要求捞回已降级候选。默认选择不得越过隐私或发布门禁。

## Failure and downgrade rules

全源阅读证据不足时停止抽取。V1/V2/V3 任一失败，候选降级为 knowledge 或 supporting evidence，并记录原因。测试未达阈值时不得安装。缺 locator、完成标准或边界时退回 RIA++ 编辑。原始证据不可被校订稿覆盖。
