# Extraction contract

## Five content types

`framework` 和 `principle` 可以创建技能候选并进入 V1/V2/V3。`case`、`counter-example`、`glossary` 默认是 supporting evidence；只有在人工确认其本身具备可复用动作时，才允许升级为候选。

## `skill_candidate` schema

```yaml
skill_candidate:
  id: candidate-stable-id
  content_type: framework # framework | principle
  claim: concise callable claim
  trigger: when this candidate should run
  sources:
    - source_id: source-stable-id
      locator: page, timestamp, section, or paragraph
      quote: short direct evidence
      chunk_id: ingestion chunk id
  verification:
    v1_cross_context: pending
    v2_predictive_power: pending
    v3_exclusivity: pending
```

`sources` 可以有多项。每项必须同时提供 `locator`、`quote`、`chunk_id`，以便从候选回查原始证据。

## `supporting_evidence` schema

```yaml
supporting_evidence:
  id: evidence-stable-id
  content_type: case # case | counter-example | glossary
  bound_to:
    - candidate-stable-id
  relation: supports # supports | limits | contradicts | defines
  sources:
    - source_id: source-stable-id
      locator: page, timestamp, section, or paragraph
      quote: short direct evidence
      chunk_id: ingestion chunk id
```

`bound_to` 必须显式列出候选 id；未绑定证据留在知识摘要，不参与技能验证。不得为了凑候选而把例子或术语表伪装成 framework。
