> English translation of [docs/ops/planning/translation-agent/20261120-思考档位.md](../../../../../../docs/ops/planning/translation-agent/20261120-思考档位.md). The Chinese original is authoritative.

# Thinking Level

2026-11-20. Batch 3, Step 3 (3c).

## Background

Sonnet reviewed section 8: "Thinking Level for Initial Translation and Retranslation."  Haiku uses "low" (`agent_flow.agent_effort`), based on the A/B test results from the paper formula dated 2026-10-31 (the formula is exposed, the number of '$' symbols is not balanced, and there are missing submissions, all resulting in a 32% reduction in output and a 30% increase in speed per page).  The thinking level for humanities texts translated by section has not been tested.

Additionally, it was discovered that the evaluation script previously did not include `agent.effort`, and requests did not include the "thinking" field. Haiku 5.5 defaults to "medium" for thinking.  The blind reviews in previous rounds were actually all "medium," which is different from the "low" setting used in the official process. The evaluation script now uses `EVAL_EFFORT` and sets the thinking level in the same way as the official process.

## Blind Review

Using the refined prompt and three examples ("The Interloper," pages 12-17 and 46-51; "Infidelity," pages 70-75), each example was translated once at both "low" and "medium" thinking levels. X and Y were randomly assigned.
Output tokens: "low" produced approximately 28,000 tokens, while "medium" produced approximately 53,000 tokens (including the "thinking" component).  The results revealed that all three examples labeled as "X" were actually translated at the "low" level.

User feedback: "Enabling thinking provides limited improvement and is not as good as not using it."  "Using a 'low' thinking level is sufficient."

## Decision

Continue using the "low" setting and do not modify the code.  It has not been tested to completely disable thinking (`{"type": "disabled"}`). If disabling is desired, a blind review should first be conducted to compare the "low" setting with the disabled setting.