> English translation of [docs/ops/planning/reader-ask/20261129-百炼Responses思考五档.md](../../../../../../docs/ops/planning/reader-ask/20261129-百炼Responses思考五档.md). The Chinese original is authoritative.

# Reflections on the Qwen3.8 model following the "Bai Lian" agreement (November 29, 2026)

## Causes/Origins/Reasons

The user used the qwen3.8-flash model in the reading page question section and selected the OpenAI Responses protocol.
(``openai_responses|https://dashscope.aliyuncs.com/compatible-mode/v1|qwen3.8-flash`），提问窗只有一个「认不出来」的开关，
The user was unable to adjust the "thinking level" (the user's original words: "Our own AI on the front end cannot adjust the thinking level," and they selected "Let the backend handle it," which resulted in the front-end conversation being transferred to the backend).

Reason: In the `thinking_models.json` file, the two entries for the "Baidian Qwen3.8" model only specify `protocols: ["openai"]`. This causes the responses to be categorized under "Qwen3.8 self-deployment (OpenAI Responses)," which only has "off" and "on" options, and the actual behavior is still being guessed.

## Actual Performance (with user consent, using qwen3.8-flash, a total of 14 requests)

| Method | Result |
|---|---|
| No field specified | Thinks (simple question, 125 tokens) |
| `reasoning.effort: none` | Does not think (0 tokens, 0.5 seconds) |
| `enable_thinking: false` | Does not think (0 tokens, 0.5 seconds) |
| `reasoning.effort: low / medium / high` | Thinks, with roughly similar lengths (medium difficulty questions, 925 / 1068 / 1055 tokens) |
| `enable_thinking: true` + `thinking_budget: 300 / 4000` | Thinks; with a budget of 300, it does not get stuck (807 tokens); with a budget of 4000, it produces 1318 tokens. |

All the values are 200. The `enable_thinking` and `thinking_budget` parameters at the top level do not produce any errors. In other words, currently, only the "on" and "off" options are working for the `/responses` setting in Baolian.

## User Feedback: Still awarding five stars

The user was asked: "Should I only offer an on/off switch?" or "Should I still provide the five levels of adjustment?" or "Should I automatically switch to Chat mode?" The user selected: "Please still provide the five levels of adjustment."

- Add two more options (placed before "Self-Deployment (OpenAI Responses)"): "Bai Lian + Responses" for qwen3.8-flash (defaults to off), and other Qwen3.8 models (defaults to "max").
- "off": `enable_thinking: false` + `reasoning.effort: none`. This setting reverts to only providing the "effort" output, then further to only providing the "enable_thinking" output, and finally, disables both.
- "low / medium / high / max": `enable_thinking: true` + `thinking_budget` (2048 / 8192 / 16384 / 32768, the same as the Chat option) + `reasoning.effort` (the "max" setting outputs "high"; "xhigh" has not been tested). If the response returns a 400 error, it will revert to only providing the "effort" output, and then to only providing `enable_thinking: true`.
- The "checked" option displays empirically tested results, not guesses, and will not prompt the user with a reminder that the setting might not be working.
- The translation will use the fields specified in the configuration ( `responses_thinking_candidates`) without modification.
- In the future, "Bai Lian" will allow the "effort" or "budget" settings to affect the `/responses` section, which will naturally create distinctions between the different levels. If users find the intermediate levels ineffective, they can switch to only using the on/off switch.
