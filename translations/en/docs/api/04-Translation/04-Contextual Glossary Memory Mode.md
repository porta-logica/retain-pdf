> English translation of [docs/api/04-翻译/04-上下文术语记忆模式.md](../../../../../docs/api/04-翻译/04-上下文术语记忆模式.md). The Chinese original is authoritative.

# Context, Terminology, and Memory Modes

These three fields control the scope of prompt injection and should not disable the final quality safeguard.

## `context_mode`

Possible values:

- `needed`: Default. Only injects context before and after items that require it, such as incomplete snippets, continuations, and image captions.
- `all`: Reverts to the more extensive "full neighborhood context" behavior.
- `off`: Disables context injection.

## `glossary_mode`

Possible values:

- `matched`: Default. Only injects terms that match the current item or batch.
- `all`: Injects the entire glossary.
- `off`: Disables glossary injection.

## `memory_mode`

Possible values:

- `matched`: Default. Only injects document memories that match the current item or batch.
- `broad`: Injects a broader, document-level summary.
- `off`: Disables memory injection.

## Quality Safeguard

These options only affect the prompt budget. Items with `should_translate=true` should not be translated into empty text as a result of these options. Empty translations, severe English remnants, and placeholder errors should still be routed to the correction pipeline.