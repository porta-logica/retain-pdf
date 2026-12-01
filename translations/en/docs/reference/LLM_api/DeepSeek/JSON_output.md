> English translation of [docs/reference/LLM_api/DeepSeek/JSON_output.md](../../../../../../docs/reference/LLM_api/DeepSeek/JSON_output.md). The Chinese original is authoritative.

In many scenarios, users need to ensure that the model outputs strictly in JSON format to structure the output, making it easier for subsequent logic to parse.

DeepSeek provides a JSON Output feature to ensure that the model outputs valid JSON strings.

Important Notes:
* Set the `response_format` parameter to `{'type': 'json_object'}`.
* The system or user prompt must contain the word "json" and provide an example of the desired JSON format to guide the model in outputting valid JSON.
* Set the `max_tokens` parameter appropriately to prevent the JSON string from being truncated.
* When using the JSON Output feature, the API may occasionally return an empty `content`. We are actively working to optimize this issue. You can try modifying the prompt to mitigate this problem.

Example Code:
Here is a complete Python code example demonstrating the use of the JSON Output feature:

```python
import json
from openai import OpenAI

client = OpenAI(
    api_key="<your api key>",
    base_url="https://api.deepseek.com",
)

system_prompt = """
The user will provide some exam text. Please parse the "question" and "answer" and output them in JSON format. 

EXAMPLE INPUT: 
Which is the highest mountain in the world? Mount Everest.

EXAMPLE JSON OUTPUT:
{
    "question": "Which is the highest mountain in the world?",
    "answer": "Mount Everest"
}
"""

user_prompt = "Which is the longest river in the world? The Nile River."

messages = [{"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}]

response = client.chat.completions.create(
    model="deepseek-v4-pro",
    messages=messages,
    response_format={
        'type': 'json_object'
    }
)

print(json.loads(response.choices[0].message.content))
```

The model will output:

```json
{
    "question": "Which is the longest river in the world?",
    "answer": "The Nile River"
}
```