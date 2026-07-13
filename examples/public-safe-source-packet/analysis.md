---
content_type: principle
core_claim: "A handoff needs an observable state, a next action, and a stop condition."
use_value: "Makes a small operational handoff checkable by both participants."
memory_type: knowledge
reuse_scope: synthetic training example
callable_by: [operator, reviewer]
output_forms: [checklist, knowledge-digest]
example_use: "Draft a handoff note for a lab exercise."
source_reading: complete
publication_check: passed
---

# Analysis

## Adler structure

The source has a three-field procedure, a read-back action, an acceptance condition, and a stop rule. It addresses loss of context during an operator change.

## Adler interpretation

“Current state” means something both people can observe. The next action must be safe under that state. The stop condition prevents action when the note and the machine disagree. Evidence: `source.md#L3-L5`.

## Adler criticism

The source is synthetic. It offers no measurements from a real workshop and does not establish that three fields cover every safety-critical handoff. A real procedure would need domain review.

## Adler application

Keep this as reusable knowledge: a small handoff can be checked by comparing a written state with direct observation. Do not promote it to a safety skill without cross-context evidence, predictive tests, and an exclusivity check.
