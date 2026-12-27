"""Self-contained agent Model invocation：Streaming requests for three protocols，Key events that led to the development of core insights（See ``retainpdf_ask_agent.server``）.

Request body using a translation engine ``model_wire`` The constructor（Use the same writing style, thinking level, and image formats as the translation），Reopen the stream：

- Anthropic Messages：``thinking_delta`` → Thinking（Claude Provide only the summary，Need ``thinking.display = summarized``），``text_delta`` → Main text；Usage ``message_start`` / ``message_delta``
  （Input = input + cache_read + cache_creation）。The final piece in the last round ``cache_control``，Then, when asking a question, refer to the previous conversation for context.
- OpenAI Chat：``delta.reasoning_content``（DeepSeek,Qwen This type of）→ Thinking，``delta.content`` → Main text；
  ``stream_options.include_usage`` The remaining quantity to be used，Cache hit rate in ``prompt_tokens_details.cached_tokens``（DeepSeek Yes
  ``prompt_cache_hit_tokens``）。 The caching mechanism for these service providers is automatic.
- OpenAI Responses：``response.reasoning_summary_text.delta`` → Thinking（I'd like ``reasoning.summary = auto``），
  ``response.output_text.delta`` → Main text，``response.completed`` Quantity for use.

Thinking modes（2026-11-26）：When not changing gears, use the "deep thinking" method to switch fields（``model_wire.setting_thinking_candidates``，Just like translation）；Changes made in the conversation
（``thinking_level``）According to the table ``model_wire.thinking_menu`` Send them in that order. All three protocols should be sent in the order specified as candidates，Service provider response 400 Let's try a different way of writing it，Finally, without the "thought" field.
``thinking_options`` Submit to the core report ``configOptions`` The gear used（Chinese name, description）Compared to the current standard（Remember the last time you voted, and which candidate you preferred）.

Cancel：Unmark after reading each line，If you disable it, the connection will be terminated.HTTP Error handling ``RuntimeError``（The status code and a description for the service provider，Without key）.

Tools（Reading，2026-11-25）：Core provided ``tools``（Name, Description,JSON Schema）And ``tool_choice``（``auto`` / ``none``）Please add the relevant notation from each source，
The final output is generated after the tool calls in the flow are completed ``("tool_call", {id, name, arguments})``，Final output ``("native", …)``——The items that need to be brought back exactly as they were in this round's responses：

- Anthropic：The entire content block（Signature for the "Thinking Block"，When returning tools or equipment that have been used for thinking, they must be returned in their original condition；``tool_use`` of ``input_json_delta`` Molded JSON）.
  The tool's output is found in the next user message ``tool_result`` Block，The images are placed directly within the blocks. The last message received for each request is cached，Next, read from the cache.
- OpenAI Chat：``delta.tool_calls`` Press ``index`` Combination；``reasoning_content`` Make a note and follow this trend（DeepSeek When using the thought pattern adjustment tool, please bring it back with you）.
  The tool's results are: ``role: tool`` News（It can only be text），Create a new user message.
- Responses：``response.output_item.done`` in ``function_call``；The result is ``function_call_output``，Create a new user message.
  Do not return without the specified item ``id``、Without reasoning items（``store: false`` The service staff couldn't find any record of the service）.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import threading
import uuid
from typing import Any, Iterator

import requests

from retainpdf_translation.llm.providers.deepseek.client import DEFAULT_BASE_URL
from retainpdf_translation.llm.providers.deepseek.client import build_headers
from retainpdf_translation.llm.providers.deepseek.client import chat_completions_url
from retainpdf_translation.llm.shared import model_wire

ANTHROPIC_DEFAULT_BASE_URL = "https://api.anthropic.com/v1"
CONNECT_TIMEOUT_SECS = 15
READ_TIMEOUT_SECS = 180
ERROR_BODY_CHARS = 300

Event = tuple[str, Any]


def _stop_reason(raw: Any) -> str:
    value = str(raw or "")
    if value in ("max_tokens", "length", "max_output_tokens"):
        return "max_tokens"
    if value in ("refusal", "content_filter"):
        return "refusal"
    return "end_turn"


def _http_error(response: requests.Response) -> RuntimeError:
    try:
        payload = response.json()
        error = payload.get("error") if isinstance(payload, dict) else None
        detail = (error.get("message") if isinstance(error, dict) else error) or payload
    except ValueError:
        detail = response.text
    return RuntimeError(f"Model service response HTTP {response.status_code}：{str(detail)[:ERROR_BODY_CHARS]}")


def _sse_events(response: requests.Response, cancel: threading.Event) -> Iterator[tuple[str, dict[str, Any]]]:
    """SSE → (Event Name, data of JSON).``[DONE]`` And not JSON of data Skip.

    All items are subject to UTF-8 Read：``text/event-stream`` Not written charset Time requests Press ISO-8859-1 Decode，The Chinese text has become completely garbled（Things captured during end-to-end testing）."""
    response.encoding = "utf-8"
    event = ""
    for raw in response.iter_lines(decode_unicode=True):
        if cancel.is_set():
            return
        line = raw if isinstance(raw, str) else (raw or b"").decode("utf-8", "replace")
        if not line:
            event = ""
            continue
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data = line[5:].strip()
            if not data or data == "[DONE]":
                continue
            try:
                payload = json.loads(data)
            except ValueError:
                continue
            if isinstance(payload, dict):
                yield event or str(payload.get("type") or ""), payload


def _mark_history_cache(body: dict[str, Any]) -> None:
    """Anthropic：The second to last item（Previous responses）The last piece of the cache is broken，For the next question, read from the cache. Do not interrupt when only one question is asked."""
    turns = body.get("messages") or []
    if len(turns) < 3:
        return
    previous = turns[-2]
    content = previous.get("content")
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else list(content or [])
    if blocks and isinstance(blocks[-1], dict):
        blocks[-1] = {**blocks[-1], "cache_control": {"type": "ephemeral"}}
        previous["content"] = blocks


# Adaptive thinking allocates a budget for answering questions based on the difficulty level（2026-11-27）：Claude New model use effort Reflect on，Thinking token It also helps max_tokens Inside，
# Originally, it was fixed 16384（model_wire Default）In max The entire document will be consumed，The answer is blank（Real-device front-end testing：claude-haiku-5-5 max File
# 76 In 1 second stop_reason=max_tokens）. As the gear ratio increases, the maximum output speed also increases，Maximum 64000（Haiku 4.5 Maximum output；5 All of them are 128K）.
# Just the upper limit：No cost involved. Just ask questions，Translation requests should not be submitted here.
ADAPTIVE_EFFORT_MAX_TOKENS = {"medium": 24576, "high": 32768, "xhigh": 49152, "max": 64000}


def _effort_max_tokens(body: dict[str, Any], fields: dict[str, Any]) -> None:
    """Based on this recent thought log（``output_config.effort``）Take ``max_tokens`` Lift ``ADAPTIVE_EFFORT_MAX_TOKENS``，Only rise, not fall."""
    effort = str((fields.get("output_config") or {}).get("effort") or "")
    floor = ADAPTIVE_EFFORT_MAX_TOKENS.get(effort)
    if floor and int(body.get("max_tokens") or 0) < floor:
        body["max_tokens"] = floor


def _with_summarized_thinking(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Claude Original text: "不给思考"，Provide only the summary，Also, it is important to ``thinking.display = summarized`` Just posted（If you don't write, then omitted，No posts）.
    Each method of thinking should first be tested，I don't agree（400）Remove it again；The original return order remains unchanged."""
    expanded: list[dict[str, Any]] = []
    for fields in candidates:
        thinking = fields.get("thinking")
        if isinstance(thinking, dict) and thinking.get("type") in ("adaptive", "enabled"):
            expanded.append({**fields, "thinking": {**thinking, "display": "summarized"}})
        expanded.append(fields)
    return expanded


def _split_tool_turns(messages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Future messages related to this survey tool（With ``tool_calls`` The response,``tool`` Results）All at the end：As before, use it as usual ``model_wire`` Change the way it's written，Each company will then replace the parts themselves."""
    for index, message in enumerate(messages):
        if message.get("role") == "tool" or (message.get("role") == "assistant" and message.get("tool_calls") is not None):
            return messages[:index], messages[index:]
    return messages, []


def _arguments(call: dict[str, Any]) -> dict[str, Any]:
    arguments = call.get("arguments")
    return arguments if isinstance(arguments, dict) else {}


def _data_url(image: dict[str, Any]) -> str:
    return f"data:{image.get('mime_type') or 'image/jpeg'};base64,{image.get('data') or ''}"


IMAGES_NOTE = "Page diagrams retrieved using the tools above："


def _anthropic_tool_turns(suffix: list[dict[str, Any]]) -> list[dict[str, Any]]:
    turns: list[dict[str, Any]] = []
    for message in suffix:
        if message.get("role") == "assistant":
            native = message.get("native")
            if isinstance(native, dict) and native.get("protocol") == "anthropic" and native.get("content"):
                blocks = copy.deepcopy(native["content"])
            else:
                blocks = ([{"type": "text", "text": message["content"]}] if message.get("content") else []) + [
                    {"type": "tool_use", "id": call["id"], "name": call["name"], "input": _arguments(call)}
                    for call in message.get("tool_calls") or []
                ]
            turns.append({"role": "assistant", "content": blocks})
        elif message.get("role") == "tool":
            content: list[dict[str, Any]] = [{"type": "text", "text": str(message.get("content") or "（Empty）")}]
            content += [{"type": "image", "source": {"type": "base64", "media_type": image.get("mime_type") or "image/jpeg", "data": image.get("data") or ""}}
                        for image in message.get("images") or []]
            block = {"type": "tool_result", "tool_use_id": message.get("tool_call_id"), "content": content}
            if message.get("is_error"):
                block["is_error"] = True
            if turns and turns[-1]["role"] == "user":
                turns[-1]["content"].append(block)
            else:
                turns.append({"role": "user", "content": [block]})
    return turns


def _mark_last_message(body: dict[str, Any]) -> None:
    """Anthropic：The final message's last cached chunk（Use a tool every round，For the next round, all data will be read from the cache）."""
    turns = body.get("messages") or []
    if not turns:
        return
    last = turns[-1]
    content = last.get("content")
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else list(content or [])
    if blocks and isinstance(blocks[-1], dict):
        blocks[-1] = {**blocks[-1], "cache_control": {"type": "ephemeral"}}
        last["content"] = blocks


def _anthropic(messages, cancel, *, model, base_url, api_key, candidates, tools=None, tool_choice=None) -> Iterator[Event]:
    url = model_wire.anthropic_messages_url(base_url or ANTHROPIC_DEFAULT_BASE_URL)
    headers = model_wire.anthropic_headers(api_key)
    candidates = _with_summarized_thinking(candidates)
    prefix, suffix = _split_tool_turns(messages)
    response = None
    for index, fields in enumerate(candidates):
        body = model_wire.anthropic_body(model=model, messages=prefix, temperature=None, response_format=None, thinking_fields=fields)
        _effort_max_tokens(body, fields)
        body["stream"] = True
        _mark_history_cache(body)
        if tools:
            body["messages"] += _anthropic_tool_turns(suffix)
            body["tools"] = [{"name": tool["name"], "description": tool["description"], "input_schema": tool["parameters"]} for tool in tools]
            body["tool_choice"] = {"type": tool_choice or "auto"}
            _mark_last_message(body)
        response = requests.post(url, headers=headers, json=body, stream=True, timeout=(CONNECT_TIMEOUT_SECS, READ_TIMEOUT_SECS))
        # The model doesn't recognize this type of thinking（400）Let's try a different approach；Report any other errors directly
        if response.status_code == 400 and index < len(candidates) - 1:
            response.close()
            continue
        break
    assert response is not None
    if response.status_code >= 400:
        raise _http_error(response)
    usage: dict[str, int] = {}
    blocks: dict[int, dict[str, Any]] = {}
    partial_json: dict[int, str] = {}
    with response:
        for event, data in _sse_events(response, cancel):
            if event == "message_start":
                raw = (data.get("message") or {}).get("usage") or {}
                cache_read = int(raw.get("cache_read_input_tokens") or 0)
                cache_write = int(raw.get("cache_creation_input_tokens") or 0)
                usage.update({
                    "input_tokens": int(raw.get("input_tokens") or 0) + cache_read + cache_write,
                    "cache_read_tokens": cache_read,
                    "cache_write_tokens": cache_write,
                })
            elif event == "content_block_start":
                block = data.get("content_block")
                if isinstance(block, dict):
                    blocks[int(data.get("index") or 0)] = dict(block)
            elif event == "content_block_delta":
                index = int(data.get("index") or 0)
                block = blocks.setdefault(index, {})
                delta = data.get("delta") or {}
                if delta.get("type") == "thinking_delta" and delta.get("thinking"):
                    block["thinking"] = str(block.get("thinking") or "") + delta["thinking"]
                    yield "thought", delta["thinking"]
                elif delta.get("type") == "text_delta" and delta.get("text"):
                    block["text"] = str(block.get("text") or "") + delta["text"]
                    yield "text", delta["text"]
                elif delta.get("type") == "signature_delta":
                    block["signature"] = str(block.get("signature") or "") + str(delta.get("signature") or "")
                elif delta.get("type") == "input_json_delta":
                    partial_json[index] = partial_json.get(index, "") + str(delta.get("partial_json") or "")
            elif event == "content_block_stop":
                index = int(data.get("index") or 0)
                block = blocks.get(index) or {}
                if block.get("type") == "tool_use":
                    raw_input = partial_json.get(index, "")
                    try:
                        block["input"] = json.loads(raw_input) if raw_input.strip() else (block.get("input") or {})
                    except ValueError:
                        block["input"] = {}
                        yield "tool_call", {"id": block.get("id"), "name": block.get("name"), "arguments": raw_input}
                        continue
                    yield "tool_call", {"id": block.get("id"), "name": block.get("name"), "arguments": block["input"]}
            elif event == "message_delta":
                raw = data.get("usage") or {}
                if raw.get("output_tokens") is not None:
                    usage["output_tokens"] = int(raw["output_tokens"])
                reason = (data.get("delta") or {}).get("stop_reason")
                if reason:
                    yield "stop", _stop_reason(reason)
            elif event == "error":
                raise RuntimeError(f"Model service error：{str((data.get('error') or {}).get('message') or data)[:ERROR_BODY_CHARS]}")
    if tools and blocks:
        content = [_clean_block(blocks[index]) for index in sorted(blocks)]
        # Empty text block Anthropic Not accepting
        yield "native", {"protocol": "anthropic", "content": [block for block in content if block.get("type") != "text" or block.get("text")]}
    if usage:
        yield "usage", usage


def _clean_block(block: dict[str, Any]) -> dict[str, Any]:
    """Only the fields specified in the request should be returned（The stream text The block may be empty citations）."""
    kind = block.get("type")
    keep = {"thinking": ("type", "thinking", "signature"), "redacted_thinking": ("type", "data"), "text": ("type", "text"),
            "tool_use": ("type", "id", "name", "input")}.get(str(kind))
    return {key: block[key] for key in keep if key in block} if keep else block


def _openai_tool_specs(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"type": "function", "function": {"name": tool["name"], "description": tool["description"], "parameters": tool["parameters"]}}
            for tool in tools]


def _chat_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Neutral message → Chat Completions：The tool's output can only be text，This round of retrieved data includes a separate section for user messages, followed by the results."""
    out: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []

    def flush() -> None:
        if images:
            out.append({"role": "user", "content": [{"type": "text", "text": IMAGES_NOTE},
                                                    *({"type": "image_url", "image_url": {"url": _data_url(image)}} for image in images)]})
            images.clear()

    for message in model_wire.merge_system_messages(messages):
        role = message.get("role")
        if role == "tool":
            out.append({"role": "tool", "tool_call_id": message.get("tool_call_id"), "content": str(message.get("content") or "（Empty）")})
            images.extend(message.get("images") or [])
            continue
        flush()
        if role == "assistant" and message.get("tool_calls") is not None:
            turn: dict[str, Any] = {"role": "assistant", "content": message.get("content") or "", "tool_calls": [
                {"id": call["id"], "type": "function",
                 "function": {"name": call["name"], "arguments": json.dumps(_arguments(call), ensure_ascii=False)}}
                for call in message["tool_calls"]]}
            native = message.get("native")
            if isinstance(native, dict) and native.get("reasoning_content"):
                turn["reasoning_content"] = native["reasoning_content"]
            out.append(turn)
        else:
            out.append({key: value for key, value in message.items() if key in ("role", "content")})
    flush()
    return out


def _parse_arguments(raw: str) -> Any:
    try:
        return json.loads(raw) if raw.strip() else {}
    except ValueError:
        return raw  # Core recognition is not about identifying objects，Respond to the model and say that the parameters are incorrect


def _post_first_accepted(url: str, headers: dict[str, str], bodies: list[dict[str, Any]]) -> requests.Response:
    """Present the candidate options for the "Thinking" field one by one：Service provider response 400（Most people don't think in this way）Let's switch to the next one，The last one（Without the "thinking" field）Report any errors as usual."""
    response = None
    for index, body in enumerate(bodies):
        response = requests.post(url, headers=headers, json=body, stream=True, timeout=(CONNECT_TIMEOUT_SECS, READ_TIMEOUT_SECS))
        if response.status_code == 400 and index < len(bodies) - 1:
            response.close()
            continue
        break
    assert response is not None
    return response


def _openai_chat(messages, cancel, *, model, base_url, api_key, candidates, tools=None, tool_choice=None) -> Iterator[Event]:
    base_url = base_url or DEFAULT_BASE_URL
    url = chat_completions_url(base_url)
    headers = build_headers(api_key, base_url)
    base = {"model": model, "messages": _chat_messages(messages), "stream": True, "stream_options": {"include_usage": True}}
    if tools:
        base["tools"] = _openai_tool_specs(tools)
        base["tool_choice"] = tool_choice or "auto"
    response = _post_first_accepted(url, headers, [{**base, **fields} for fields in candidates])
    if response.status_code >= 400:
        raise _http_error(response)
    usage: dict[str, int] = {}
    calls: dict[int, dict[str, str]] = {}
    reasoning: list[str] = []
    with response:
        for _, data in _sse_events(response, cancel):
            for choice in data.get("choices") or []:
                delta = choice.get("delta") or {}
                if delta.get("reasoning_content"):
                    reasoning.append(delta["reasoning_content"])
                    yield "thought", delta["reasoning_content"]
                if delta.get("content"):
                    yield "text", delta["content"]
                for fragment in delta.get("tool_calls") or []:
                    if not isinstance(fragment, dict):
                        continue
                    call = calls.setdefault(int(fragment.get("index") or 0), {"id": "", "name": "", "arguments": ""})
                    function = fragment.get("function") or {}
                    call["id"] = call["id"] or str(fragment.get("id") or "")
                    call["name"] += str(function.get("name") or "")
                    call["arguments"] += str(function.get("arguments") or "")
                if choice.get("finish_reason"):
                    yield "stop", _stop_reason(choice["finish_reason"])
            raw = data.get("usage")
            if isinstance(raw, dict):
                details = raw.get("prompt_tokens_details") or {}
                usage = {
                    "input_tokens": int(raw.get("prompt_tokens") or 0),
                    "output_tokens": int(raw.get("completion_tokens") or 0),
                    "cache_read_tokens": int(details.get("cached_tokens") or raw.get("prompt_cache_hit_tokens") or 0),
                    "reasoning_tokens": int((raw.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0),
                }
    if not cancel.is_set():
        for index in sorted(calls):
            call = calls[index]
            yield "tool_call", {"id": call["id"] or f"call_{uuid.uuid4().hex[:12]}", "name": call["name"],
                                "arguments": _parse_arguments(call["arguments"])}
        if calls:
            yield "native", {"protocol": "openai", "reasoning_content": "".join(reasoning)}
    if usage:
        yield "usage", usage


def _responses_tool_turns(suffix: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []

    def flush() -> None:
        if images:
            items.append({"role": "user", "content": [{"type": "input_text", "text": IMAGES_NOTE},
                                                      *({"type": "input_image", "image_url": _data_url(image)} for image in images)]})
            images.clear()

    for message in suffix:
        if message.get("role") == "tool":
            items.append({"type": "function_call_output", "call_id": message.get("tool_call_id"), "output": str(message.get("content") or "（Empty）")})
            images.extend(message.get("images") or [])
            continue
        flush()
        if message.get("content"):
            items.append({"role": "assistant", "content": message["content"]})
        for call in message.get("tool_calls") or []:
            items.append({"type": "function_call", "call_id": call["id"], "name": call["name"],
                          "arguments": json.dumps(_arguments(call), ensure_ascii=False)})
    flush()
    return items


def _openai_responses(messages, cancel, *, model, base_url, api_key, candidates, tools=None, tool_choice=None) -> Iterator[Event]:
    base_url = base_url or DEFAULT_BASE_URL
    url = model_wire.responses_url(base_url)
    headers = build_headers(api_key, base_url)
    prefix, suffix = _split_tool_turns(messages)
    bodies = []
    for fields in candidates:
        body = model_wire.responses_body(model=model, messages=model_wire.merge_system_messages(prefix), temperature=None,
                                         response_format=None, thinking_fields=copy.deepcopy(fields))
        body["stream"] = True
        if isinstance(body.get("reasoning"), dict) and body["reasoning"].get("effort") not in (None, "none"):
            body["reasoning"]["summary"] = "auto"
        if tools:
            body["input"] += _responses_tool_turns(suffix)
            # strict Defaults to True，All parameters must be filled in；Our parameters have optional values
            body["tools"] = [{"type": "function", "name": tool["name"], "description": tool["description"],
                              "parameters": tool["parameters"], "strict": False} for tool in tools]
            body["tool_choice"] = tool_choice or "auto"
        bodies.append(body)
    response = _post_first_accepted(url, headers, bodies)
    if response.status_code >= 400:
        raise _http_error(response)
    called = False
    with response:
        for event, data in _sse_events(response, cancel):
            kind = event or str(data.get("type") or "")
            if kind == "response.reasoning_summary_text.delta" and data.get("delta"):
                yield "thought", data["delta"]
            elif kind == "response.output_text.delta" and data.get("delta"):
                yield "text", data["delta"]
            elif kind == "response.output_item.done" and (data.get("item") or {}).get("type") == "function_call":
                item = data["item"]
                called = True
                yield "tool_call", {"id": item.get("call_id") or f"call_{uuid.uuid4().hex[:12]}", "name": item.get("name"),
                                    "arguments": _parse_arguments(str(item.get("arguments") or ""))}
            elif kind in ("response.completed", "response.incomplete"):
                result = data.get("response") or {}
                raw = result.get("usage") or {}
                yield "usage", {
                    "input_tokens": int(raw.get("input_tokens") or 0),
                    "output_tokens": int(raw.get("output_tokens") or 0),
                    "cache_read_tokens": int((raw.get("input_tokens_details") or {}).get("cached_tokens") or 0),
                    "reasoning_tokens": int((raw.get("output_tokens_details") or {}).get("reasoning_tokens") or 0),
                }
                reason = (result.get("incomplete_details") or {}).get("reason")
                yield "stop", _stop_reason(reason) if kind == "response.incomplete" else "end_turn"
            elif kind in ("response.failed", "error"):
                error = (data.get("response") or {}).get("error") or data.get("error") or data
                raise RuntimeError(f"Model service error：{str(error)[:ERROR_BODY_CHARS]}")
    if called:
        yield "native", {"protocol": "openai_responses"}


def _profile(*, model: str, base_url: str, protocol: str, thinking: str) -> model_wire.ConnectionProfile:
    return model_wire.resolve_profile(base_url=base_url or DEFAULT_BASE_URL, model=model, protocol=protocol or None, thinking=thinking or None)


def _wire_base_url(protocol: str, base_url: str) -> str:
    """Which address should I use when changing the "thinking field"?：OpenAI When neither protocol is specified, use the default（DeepSeek），The address is the same as the one requested from Zhen Fa."""
    return base_url if protocol == model_wire.PROTOCOL_ANTHROPIC else (base_url or DEFAULT_BASE_URL)


# The name and description for each tier（2026-11-27 User："Only on and off"……"It's so strange."，To understand quickly / Okay / The difference in cost）.
# Names should be written in English, with the first letter capitalized（Same user on the same day："Think in English, not in Chinese."!"，And Claude Desktop version Effort Same）；Instructions remain in Chinese.
# The gear names on the model's side are still the same（``session/set_config_option`` Use it）.
THINKING_LABELS: dict[str, tuple[str, str]] = {
    "off": ("Off", "Direct answer：Fastest, most economical"),
    "none": ("Off", "Direct answer：Fastest, most economical"),
    "on": ("On", "Think first, then answer：More accurate solutions，Take it slow, spend more"),
    "minimal": ("Minimal", "I almost don't want to：Quick and economical"),
    "low": ("Low", "Think about it for a moment：Fast, and economical"),
    "medium": ("Medium", "Aim for a reasonable amount：A compromise between speed and accuracy"),
    "high": ("High", "Think about it for a while：More accurate solutions，Slow, tedious"),
    "xhigh": ("XHigh", "Think even further ahead：Slower, more expensive"),
    "max": ("Max", "Considering the most transparent：Most accurate，Also, it's the slowest and most inefficient"),
}
THINKING_DESCRIPTION = "The more deeply you think about it，The more accurately you answer the difficult questions, the better，However, the slower it is, the more it costs"
GUESSED_DESCRIPTION = "This model cannot recognize it，The switch may not work；After answering, it will tell you whether it has actually thought"
# The few gears that don't require thought：I turned on the "guess" function, but it didn't seem to be doing any actual thinking, which reminded me，These lack of notifications
NO_THINKING_LEVELS = ("off", "none")


_DEFAULT_MENU: Any = object()


def resolve_menu(*, model: str, base_url: str, protocol: str = "", thinking: str = "", api_key: str = "",
                 cache_file: str = "") -> model_wire.ThinkingMenu | None:
    """This table of thought connections（2026-11-27）：First, ask the service provider for their API（``thinking_probe``，Anthropic,OpenRouter,Ollama I can report），
    If the answer is not found, we will check the rules in the tables and code that we maintain（``model_wire.thinking_menu``）.The interface specification doesn't consider None。
    Gear position reported in the interface，When setting to "Automatic", use the gear ratio that I have tested and verified in the code（Regarding the gear position indicated in the interface），Otherwise, use the default settings provided by the API."""
    from retainpdf_ask_agent_engine import thinking_probe

    profile = _profile(model=model, base_url=base_url, protocol=protocol, thinking=thinking)
    wire_base_url = _wire_base_url(profile.protocol, base_url)
    known = model_wire.thinking_menu(protocol=profile.protocol, model=model, base_url=wire_base_url)
    if not api_key:
        return known
    asked, says_none = thinking_probe.provider_menu(protocol=profile.protocol, base_url=wire_base_url, model=model,
                                                     api_key=api_key, cache_file=cache_file)
    if says_none:
        return None
    if asked is None:
        return known
    if known is not None and known.level_for("auto") in asked.values():
        mapping = tuple((setting, known.level_for("auto") if setting == "auto" else level) for setting, level in asked.by_setting)
        asked = dataclasses.replace(asked, by_setting=mapping)
    return asked


def thinking_options(*, model: str, base_url: str, protocol: str = "", thinking: str = "", remembered: str = "",
                     menu: Any = _DEFAULT_MENU) -> dict[str, Any] | None:
    """Set the core thinking mode（Refer to the gear chart ``model_wire.thinking_menu``）。 The model is unrecognizable None（Not reporting this item）::

        {"options": [{"value", "name", "description"}], "current": Current level, "description": Explanation for this item,
         "guessed": Was the gear selected randomly?, "no_thinking": [The few gears that don't require thought]}

    Current level：``remembered``（The user previously selected in the question window:，2026-11-27 User sets "Remember last selection"）Use it within this gear range，
    Otherwise, it corresponds to the level of thought depth associated with a handshake.``menu`` Yes ``resolve_menu`` Verified（If I don't get the explanation, I'll just look at the table and the code to find the rules，Don't ask about the interface）."""
    profile = _profile(model=model, base_url=base_url, protocol=protocol, thinking=thinking)
    if menu is _DEFAULT_MENU:
        menu = model_wire.thinking_menu(protocol=profile.protocol, model=model, base_url=_wire_base_url(profile.protocol, base_url))
    if menu is None:
        return None
    values = menu.values()
    options = []
    for value in values:
        name, description = THINKING_LABELS.get(value, (value, ""))
        options.append({"value": value, "name": name, **({"description": description} if description else {})})
    current = remembered if remembered in values else menu.level_for(profile.thinking)
    return {
        "options": options,
        "current": current,
        "description": GUESSED_DESCRIPTION if menu.guessed else THINKING_DESCRIPTION,
        "guessed": menu.guessed,
        "source": menu.source,
        "no_thinking": [value for value in values if value in NO_THINKING_LEVELS],
    }


def make_stream_fn(*, model: str, base_url: str, api_key: str, protocol: str = "", thinking: str = "", remembered: str = "",
                   menu: Any = _DEFAULT_MENU):
    """Assign the core with the connection configuration ``stream_fn(messages, cancel, *, tools=None, tool_choice=None, thinking_level=None)``.

    ``thinking_level`` It is used in conversations ``session/set_config_option`` Modified gear position（``thinking_options`` One of the values reported）：If a value is assigned, then the corresponding gear setting from the table should be output；
    I haven't given enough thought to the implications of shaking hands（The same method applies to both translation and interpretation，``auto`` Do not add anything to models that have not been tested）；``remembered``（The previous selection，``thinking_options`` Reported as the current standard）
    Just specify the gear in the gear chart；The position table refers to either the table obtained through the API or the table that we maintain（``menu.source`` Not code），If the field hasn't been changed, use the current value reported for that field
    （The reported and sent information should match；The rules in the code should be followed to switch fields based on the settings，Just like translation）."""
    profile = _profile(model=model, base_url=base_url, protocol=protocol, thinking=thinking)
    wire_base_url = _wire_base_url(profile.protocol, base_url)
    if menu is _DEFAULT_MENU:
        menu = model_wire.thinking_menu(protocol=profile.protocol, model=model, base_url=wire_base_url)
    if menu is not None and remembered in menu.values():
        initial = menu.candidates(remembered)
    elif menu is not None and menu.source != "code":
        initial = menu.candidates(menu.level_for(profile.thinking))
    else:
        initial = model_wire.setting_thinking_candidates(protocol=profile.protocol, model=model, base_url=wire_base_url, thinking=profile.thinking)
    options = {"model": model, "base_url": base_url, "api_key": api_key}
    if profile.protocol == model_wire.PROTOCOL_ANTHROPIC:
        target = _anthropic
    elif profile.protocol == model_wire.PROTOCOL_OPENAI_RESPONSES:
        target = _openai_responses
    else:
        target = _openai_chat

    def stream(messages: list[dict[str, Any]], cancel: threading.Event, *, tools: list[dict[str, Any]] | None = None,
               tool_choice: str | None = None, thinking_level: str | None = None) -> Iterator[Event]:
        if thinking_level and menu is not None:
            candidates = menu.candidates(thinking_level)
        else:
            candidates = copy.deepcopy(initial)
        return target(messages, cancel, tools=tools, tool_choice=tool_choice, candidates=candidates, **options)

    return stream


__all__ = ["THINKING_LABELS", "make_stream_fn", "resolve_menu", "thinking_options"]
