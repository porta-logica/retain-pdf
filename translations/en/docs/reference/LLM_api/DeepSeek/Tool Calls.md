> English translation of [docs/reference/LLM_api/DeepSeek/Tool Calls.md](<../../../../../../docs/reference/LLM_api/DeepSeek/Tool Calls.md>). The Chinese original is authoritative.

Tool Calls let the model call external tools to extend its own capabilities.

Non-thinking mode
Sample code
Using getting the weather at the user's current location as an example, this shows complete Python code that uses Tool Calls.

For the exact API format of Tool Calls, see the chat completion documentation.

from openai import OpenAI

def send_messages(messages):
    response = client.chat.completions.create(
        model="deepseek-v4-pro",
        messages=messages,
        tools=tools
    )
    return response.choices[0].message

client = OpenAI(
    api_key="<your api key>",
    base_url="https://api.deepseek.com",
)

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get weather of a location, the user should supply a location first.",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "The city and state, e.g. San Francisco, CA",
                    }
                },
                "required": ["location"]
            },
        }
    },
]

messages = [{"role": "user", "content": "How's the weather in Hangzhou, Zhejiang?"}]
message = send_messages(messages)
print(f"User>\t {messages[0]['content']}")

tool = message.tool_calls[0]
messages.append(message)

messages.append({"role": "tool", "tool_call_id": tool.id, "content": "24℃"})
message = send_messages(messages)
print(f"Model>\t {message.content}")

The execution flow of this example is as follows:

User: asks about the current weather
Model: returns function get_weather({location: 'Hangzhou'})
User: calls function get_weather({location: 'Hangzhou'}) and passes the result to the model.
Model: returns natural language, "The current temperature in Hangzhou is 24°C."
Note: in the code above, the functionality of the get_weather function must be provided by the user; the model itself does not execute any function.

Thinking mode
Starting with DeepSeek-V3.2, the API supports tool calls in thinking mode; see Thinking mode for details.

strict mode (Beta)
In strict mode, when the model outputs a Function call it strictly follows the format requirements of the Function's JSON Schema, ensuring that the Function the model outputs matches the user's definition. strict mode can be used for tool calls in both thinking and non-thinking mode.

To use strict mode:

The user needs to set base_url="https://api.deepseek.com/beta" to enable Beta features
In the tools list passed in, every function must set the strict property to true
The server validates the JSON Schema of the Functions passed in by the user; if it does not conform to the specification, or contains JSON Schema types the server does not support, an error message is returned
Below is a sample tool definition in strict mode:

{
    "type": "function",
    "function": {
        "name": "get_weather",
        "strict": true,
        "description": "Get weather of a location, the user should supply a location first.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city and state, e.g. San Francisco, CA",
                }
            },
            "required": ["location"],
            "additionalProperties": false
        }
    }
}

JSON Schema types supported in strict mode
object
string
number
integer
boolean
array
enum
anyOf
object type
object defines a nested structure of key-value pairs, where properties defines the schema of each key (property) in the object. All properties of every object must be set as required, and the additionalProperties property in the object must be false.

Example:

{
    "type": "object",
    "properties": {
        "name": { "type": "string" },
        "age": { "type": "integer" }
    },
    "required": ["name", "age"],
    "additionalProperties": false
}

string type
Supported parameters:
pattern: constrain the string's format with a regular expression
format: validate against predefined common formats; currently supported:
email: email address
hostname: host name
ipv4: IPv4 address
ipv6: IPv6 address
uuid: uuid
Unsupported parameters
minLength
maxLength
Example:

{
    "type": "object",
    "properties": {
        "user_email": {
            "type": "string",
            "description": "The user's email address",
            "format": "email" 
        },
        "zip_code": {
            "type": "string",
            "description": "Six digit postal code",
            "pattern": "^\\d{6}$"
        }
    }
}

number/integer type
Supported parameters
const: fixes the number to a constant
default: the number's default value
minimum: minimum value
maximum: maximum value
exclusiveMinimum: not less than
exclusiveMaximum: not greater than
multipleOf: the number output is a multiple of this value
Example:

{
    "type": "object",
    "properties": {
        "score": {
            "type": "integer",
            "description": "A number from 1-5, which represents your rating, the higher, the better",
            "minimum": 1,
            "maximum": 5
        }
    },
    "required": ["score"],
    "additionalProperties": false
}

array type
Unsupported parameters
minItems
maxItems
Example:

{
    "type": "object",
    "properties": {
        "keywords": {
            "type": "array",
            "description": "Five keywords of the article, sorted by importance",
            "items": {
                "type": "string",
                "description": "A concise and accurate keyword or phrase."
            }
        }
    },
    "required": ["keywords"],
    "additionalProperties": false
}

enum
enum ensures the output is one of several expected options; for example, in an order-status scenario, it can only be one of a limited set of statuses.

Sample:

{
    "type": "object",
    "properties": {
        "order_status": {
            "type": "string",
            "description": "Ordering status",
            "enum": ["pending", "processing", "shipped", "cancelled"]
        }
    }
}

anyOf
Matches any one of several provided schemas, which handles fields that may have several valid formats; for example, a user's account may be either an email address or a mobile phone number:

{
    "type": "object",
    "properties": {
    "account": {
        "anyOf": [
            { "type": "string", "format": "email", "description": "可以是电子邮件地址" },
            { "type": "string", "pattern": "^\\d{11}$", "description": "或11位手机号码" }
        ]
    }
  }
}

(The descriptions in the sample above read: "可以是电子邮件地址" = "can be an email address"; "或11位手机号码" = "or an 11-digit mobile phone number".)

$ref and $def
You can define modules with $def and then reference them with $ref to reduce schema repetition and modularise; $ref can also be used on its own to define recursive structures.

{
    "type": "object",
    "properties": {
        "report_date": {
            "type": "string",
            "description": "The date when the report was published"
        },
        "authors": {
            "type": "array",
            "description": "The authors of the report",
            "items": {
                "$ref": "#/$def/author"
            }
        }
    },
    "required": ["report_date", "authors"],
    "additionalProperties": false,
    "$def": {
        "authors": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "author's name"
                },
                "institution": {
                    "type": "string",
                    "description": "author's institution"
                },
                "email": {
                    "type": "string",
                    "format": "email",
                    "description": "author's email"
                }
            },
            "additionalProperties": false,
            "required": ["name", "institution", "email"]
        }
    }
}

Previous page
