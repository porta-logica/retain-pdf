> English translation of [docs/reference/LLM_api/DeepSeek/多轮对话.md](../../../../../../docs/reference/LLM_api/DeepSeek/多轮对话.md). The Chinese original is authoritative.

This guide explains how to use the DeepSeek /chat/completions API for multi-turn conversations.

The DeepSeek /chat/completions API is a "stateless" API, meaning the server does not store the context of user requests.  Therefore, for each request, the user must concatenate all previous conversation history and pass it to the conversation API.

The following code, written in Python, demonstrates how to concatenate the context to enable multi-turn conversations.

```python
from openai import OpenAI
client = OpenAI(api_key="<DeepSeek API Key>", base_url="https://api.deepseek.com")

# Round 1
messages = [{"role": "user", "content": "What's the highest mountain in the world?"}]
response = client.chat.completions.create(
    model="deepseek-v4-pro",
    messages=messages
)

messages.append(response.choices[0].message)
print(f"Messages Round 1: {messages}")

# Round 2
messages.append({"role": "user", "content": "What is the second?"})
response = client.chat.completions.create(
    model="deepseek-v4-pro",
    messages=messages
)

messages.append(response.choices[0].message)
print(f"Messages Round 2: {messages}")
```

In the first request, the `messages` passed to the API are:

```
[
    {"role": "user", "content": "What's the highest mountain in the world?"}
]
```

In the second request:

You need to append the model's output from the first round to the end of the `messages`.
You also need to append the new question to the end of the `messages`.
Finally, the `messages` passed to the API are:

```
[
    {"role": "user", "content": "What's the highest mountain in the world?"},
    {"role": "assistant", "content": "The highest mountain in the world is Mount Everest."},
    {"role": "user", "content": "What is the second?"}
]
```