> English translation of [docs/reference/LLM_api/DeepSeek/思考模式.md](../../../../../../docs/reference/LLM_api/DeepSeek/思考模式.md). The Chinese original is authoritative.

Thinking Mode
The DeepSeek model supports a "thinking" mode: before outputting the final answer, the model first outputs a chain of thought, which improves the accuracy of the final answer.

Thinking Mode Switch and Thinking Intensity Control
Control Parameters (OpenAI Format) | Control Parameters (Anthropic Format)
Thinking Mode Switch (1) | `{"thinking": {"type": "enabled/disabled"}}`
Thinking Intensity Control (2)(3) | `{"reasoning_effort": "high/max"}` | `{"output_config": {"effort": "high/max"}}`
(1) By default, the thinking mode is enabled.
(2) In thinking mode, for regular requests, the default effort is "high." For some complex agent-like requests (e.g., Claude Code, OpenCode), the effort is automatically set to "max."
(3) In thinking mode, for compatibility reasons, "low" and "medium" will be mapped to "high," and "xhigh" will be mapped to "max."

When using the OpenAI SDK to set the "thinking" parameter, you need to pass the "thinking" parameter in the `extra_body`:

```python
response = client.chat.completions.create(
  model="deepseek-v4-pro",
  # ...
  reasoning_effort="high",
  extra_body={"thinking": {"type": "enabled"}}
)
```

Input and Output Parameters
The thinking mode does not support the `temperature`, `top_p`, `presence_penalty`, and `frequency_penalty` parameters. Please note that setting these parameters will not cause an error, but they will not take effect.

In thinking mode, the chain of thought is returned through the `reasoning_content` parameter, which is at the same level as the `content`. In subsequent turns, you can optionally return the `reasoning_content` to the API:

- Between two user messages, if the model does not make any tool calls, the assistant's `reasoning_content` in the intermediate turn does not need to be included in the context拼接 (context concatenation), and passing it to the API in subsequent turns will be ignored. See "Multi-Turn Conversation Concatenation" for details.
- Between two user messages, if the model makes tool calls, the assistant's `reasoning_content` in the intermediate turn must be included in the context拼接, and it must be passed back to the API in all subsequent user interaction turns. See "Tool Calls" for details.

Multi-Turn Conversation Concatenation
In each turn of the conversation, the model outputs the chain of thought (`reasoning_content`) and the final answer (`content`). If there are no tool calls, the chain of thought output in the previous turn will not be concatenated into the context in the next turn, as shown in the following figure:

[Image of a diagram showing the flow of conversation turns, with and without tool calls, and how reasoning_content is included/excluded in the context.]

Example Code
The following code example, written in Python, demonstrates how to access the chain of thought and the final answer, and how to concatenate the context in a multi-turn conversation.

Non-Streaming
Streaming
```python
from openai import OpenAI
client = OpenAI(api_key="<DeepSeek API Key>", base_url="https://api.deepseek.com")

# Turn 1
messages = [{"role": "user", "content": "9.11 and 9.8, which is greater?"}]
response = client.chat.completions.create(
    model="deepseek-v4-pro",
    messages=messages,
    reasoning_effort="high"
    extra_body={"thinking": {"type": "enabled"}},
)

reasoning_content = response.choices[0].message.reasoning_content
content = response.choices[0].message.content

# Turn 2
# The reasoning_content will be ignored by the API
messages.append(response.choices[0].message)
messages.append({'role': 'user', 'content': "How many Rs are there in the word 'strawberry'?"})
response = client.chat.completions.create(
    model="deepseek-v4-pro",
    messages=messages,
    reasoning_effort="high"
    extra_body={"thinking": {"type": "enabled"}},
)
# ...
```

Tool Calls
The "thinking" mode of the DeepSeek model supports tool call functionality. Before outputting the final answer, the model can perform multiple rounds of thinking and tool calls to improve the quality of the answer, as shown in the following diagram:

[Image of a diagram showing the flow of conversation turns with tool calls, including reasoning_content.]

Please note that, unlike the turns in thinking mode without tool calls, the turns that involve tool calls must have the `reasoning_content` fully passed back to the API in all subsequent requests.

If your code does not correctly pass back the `reasoning_content`, the API will return a 400 error. Please refer to the following example code for the correct way to pass back the `reasoning_content`.

Example Code
The following is an example of using tool calls in thinking mode:

```python
import os
import json
from openai import OpenAI
from datetime import datetime

# The definition of the tools
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_date",
            "description": "Get the current date",
            "parameters": { "type": "object", "properties": {} },
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get weather of a location, the user should supply the location and date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": { "type": "string", "description": "The city name" },
                    "date": { "type": "string", "description": "The date in format YYYY-mm-dd" },
                },
                "required": ["location", "date"]
            },
        }
    },
]

# The mocked version of the tool calls
def get_date_mock():
    return datetime.now().strftime("%Y-%m-%d")

def get_weather_mock(location, date):
    return "Cloudy 7~13°C"

TOOL_CALL_MAP = {
    "get_date": get_date_mock,
    "get_weather": get_weather_mock
}

def run_turn(turn, messages):
    sub_turn = 1
    while True:
        response = client.chat.completions.create(
            model='deepseek-v4-pro',
            messages=messages,
            tools=tools,
            reasoning_effort="high",
            extra_body={ "thinking": { "type": "enabled" } },
        )
        messages.append(response.choices[0].message)
        reasoning_content = response.choices[0].message.reasoning_content
        content = response.choices[0].message.content
        tool_calls = response.choices[0].message.tool_calls
        print(f"Turn {turn}.{sub_turn}\n{reasoning_content=}\n{content=}\n{tool_calls=}")
        # If there is no tool calls, then the model should get a final answer and we need to stop the loop
        if tool_calls is None:
            break
        for tool in tool_calls:
            tool_function = TOOL_CALL_MAP[tool.function.name]
            tool_result = tool_function(**json.loads(tool.function.arguments))
            print(f"tool result for {tool.function.name}: {tool_result}\n")
            messages.append({
                "role": "tool",
                "tool_call_id": tool.id,
                "content": tool_result,
            })
        sub_turn += 1
    print()

client = OpenAI(
    api_key=os.environ.get('DEEPSEEK_API_KEY'),
    base_url=os.environ.get('DEEPSEEK_BASE_URL'),
)

# The user starts a question
turn = 1
messages = [{
    "role": "user",
    "content": "How's the weather in Hangzhou Tomorrow"
}]
run_turn(turn, messages)

# The user starts a new question
turn = 2
messages.append({
    "role": "user",
    "content": "How's the weather in Guangzhou Tomorrow"
})
run_turn(turn, messages)

In each sub-request in Turn 1, the `reasoning_content` generated in that turn is passed to the API, allowing the model to continue its previous thinking process. The `response.choices[0].message` contains all the necessary fields of the assistant message, including `content`, `reasoning_content`, and `tool_calls`. For simplicity, you can directly append the message to the end of the `messages` list using the following code:

```python
messages.append(response.choices[0].message)
```

This line of code is equivalent to:

```python
messages.append({
    'role': 'assistant',
    'content': response.choices[0].message.content,
    'reasoning_content': response.choices[0].message.reasoning_content,
    'tool_calls': response.choices[0].message.tool_calls,
})
```

And in the request in Turn 2, we are still passing the `reasoning_content` generated in Turn 1 to the API.

The example output of this code is as follows:

```
Turn 1.1
reasoning_content="The user is asking about the weather in Hangzhou tomorrow. I need to get tomorrow's date first, then call the weather function."
content="Let me check tomorrow's weather in Hangzhou for you. First, let me get tomorrow's date."
tool_calls=[ChatCompletionMessageFunctionToolCall(id='call_00_kw66qNnNto11bSfJVIdlV5Oo', function=Function(arguments='{}', name='get_date'), type='function', index=0)]
tool result for get_date: 2026-04-19

Turn 1.2
reasoning_content="Today is 2026-04-19, so tomorrow is 2026-04-20. Now I'll call the weather function for Hangzhou."
content=''
tool_calls=[ChatCompletionMessageFunctionToolCall(id='call_00_H2SCW6136vWJGq9SQlBuhVt4', function=Function(arguments='{"location": "Hangzhou", "date": "2026-04-20"}', name='get_weather'), type='function', index=0)]
tool result for get_weather: Cloudy 7~13°C

Turn 1.3
reasoning_content='The weather result is in. Let me share this with the user.'
content="Here's the weather forecast for **Hangzhou tomorrow (April 20, 2026)**:\n\n- 🌤 **Condition:** Cloudy  \n- 🌡 **Temperature:** 7°C ~ 13°C (45°F ~ 55°F)\n\nIt'll be on the cooler side, so you might want to bring a light jacket if you're heading out! Let me know if you need anything else."
tool_calls=None

Turn 2.1
reasoning_content='The user is asking about the weather in Guangzhou tomorrow. Today is 2026-04-19, so tomorrow is 2026-04-20. I can directly call the weather function.'
content=''
tool_calls=[ChatCompletionMessageFunctionToolCall(id='call_00_8URkLt5NjmNkVKhDmMcNq9Mo', function=Function(arguments='{"location": "Guangzhou", "date": "2026-04-20"}', name='get_weather'), type='function', index=0)]
tool result for get_weather: Cloudy 7~13°C

Turn 2.2
reasoning_content='The weather result for Guangzhou is the same as Hangzhou. Let me share this with the user.'
content="Here's the weather forecast for **Guangzhou tomorrow (April 20, 2026)**:\n\n- 🌤 **Condition:** Cloudy  \n- 🌡 **Temperature:** 7°C ~ 13°C (45°F ~ 55°F)\n\nIt'll be cool and cloudy, so a light jacket would be a good idea if you're going out. Let me know if there's anything else you'd like to know!"
tool_calls=None
```