> English translation of [docs/reference/LLM_api/DeepSeek/模型 & 价格.md](../../../../../../docs/reference/LLM_api/DeepSeek/模型%20&%20价格.md). The Chinese original is authoritative.

The model prices listed below are per "million tokens". A token is the smallest unit a model uses to represent natural-language text; it can be a word, a number, a punctuation mark and so on. We meter and bill based on the total number of input and output tokens of the model.

Model details
Model	deepseek-v4-flash*	deepseek-v4-pro
BASE URL (OpenAI format)	https://api.deepseek.com
BASE URL (Anthropic format)	https://api.deepseek.com/anthropic
Model version	DeepSeek-V4-Flash	DeepSeek-V4-Pro
Thinking mode	Supports non-thinking and thinking mode (default)
For how to switch, see Thinking Mode
Context length	1M
Output length	Max 384K
Features	Json Output	Supported	Supported
Tool Calls	Supported	Supported
Chat prefix completion (Beta)	Supported	Supported
FIM completion (Beta)	Non-thinking mode only	Non-thinking mode only
Price	Input per million tokens (cache hit)	0.2 yuan	1 yuan
Input per million tokens (cache miss)	1 yuan	12 yuan
Output per million tokens	2 yuan	24 yuan
* The two model names deepseek-chat and deepseek-reasoner will be deprecated in the future. For compatibility, they correspond to the non-thinking and thinking modes of deepseek-v4-flash respectively.

Deduction rules
Fee deducted = tokens consumed × model unit price; the corresponding fee is deducted directly from the topped-up balance or the granted balance. When both a topped-up balance and a granted balance exist, the granted balance is deducted first.

Product prices may change, and DeepSeek reserves the right to modify prices. Please top up according to your actual usage, and check this page regularly for the latest pricing information.
