> English translation of [docs/reference/LLM_api/DeepSeek/Token 用量计算.md](../../../../../../docs/reference/LLM_api/DeepSeek/Token%20用量计算.md). The Chinese original is authoritative.

A token is the basic unit a model uses to represent natural-language text, and it is also our billing unit; you can think of it intuitively as a "character" or a "word". Typically 1 Chinese word, 1 English word, 1 number or 1 symbol counts as 1 token.

In general, the conversion ratio between tokens and character count in the model is roughly as follows:

1 English character ≈ 0.3 tokens.
1 Chinese character ≈ 0.6 tokens.
However, because different models tokenize differently, the conversion ratios also differ. The number of tokens actually processed each time is whatever the model returns; you can see it in the usage field of the response.
