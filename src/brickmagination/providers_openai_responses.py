"""OpenAI Responses API adapter (POST /v1/responses): used for the GPT-6 models, whose tool calling needs it.

Shapes follow developers.openai.com (function tools, function_call / function_call_output items, input_image parts, reasoning
items with encrypted content for stateless replay, usage, incomplete_details), checked 2026-12-12.
Neutral stop reasons returned in Turn.stop_reason: "STOP", "MAX_TOKENS" (incomplete: max_output_tokens), "SAFETY". A response
that is failed, cancelled, queued or in progress raises ProviderError (it is not a finished reply). Same variables and base-URL
rule as the Chat Completions adapter (OPENAI_API_KEY, OPENAI_BASE_URL; see providers.py).
"""

from __future__ import annotations

import base64
import json

from .providers import (EMPTY_NOTE, PROVIDERS, ApiKeyError, ProviderError, ToolCall, Turn, announce_server, call_id, check_base_url, load_endpoint,
                        missing_key_message, redact, rejected_key_message)
from .providers_http import Transport, post_json
from .providers_openai import DEFAULT_BASE_URL, JSON_NOTE, parse_arguments


MIN_OUTPUT_TOKENS = 16


class OpenAIResponses:
    """OpenAI Responses API (POST /v1/responses): what the `openai` provider uses. The current GPT-6 models need it for
    tool calling. Stateless: store=false, and the reply's output items (reasoning items with their encrypted content
    included) are sent back verbatim on the next turn, as OpenAI's reasoning guide describes. Not yet run live."""

    provider = "openai"

    def __init__(self, model: str, api_key: str | None = None, *, base_url: str | None = None, timeout: float = 900,
                 retries: int = 3, transport: Transport | None = None, reasoning: str | None = None):
        info = PROVIDERS[self.provider]
        self.info, self.model, self.reasoning = info, model, reasoning
        self._key, url = load_endpoint(info.key_env, info.base_url_env, api_key=api_key)
        if not self._key:
            raise ApiKeyError(missing_key_message(info))
        self.base_url = check_base_url(base_url or url or DEFAULT_BASE_URL)
        announce_server("openai", self.base_url, DEFAULT_BASE_URL)
        self.timeout, self.retries = timeout, retries
        self._post = transport or post_json

    @staticmethod
    def _replay(turn) -> list:
        """The reply's output items for the next request. A turn from another provider is rebuilt from its text and calls; a
        cut-off reply with nothing in it becomes a short note."""
        raw = turn.raw if isinstance(turn.raw, list) else []
        if any(isinstance(i, dict) and i.get("type") in ("message", "function_call") for i in raw):
            return [i for i in raw if isinstance(i, dict)]
        out = [{"role": "assistant", "content": turn.text}] if turn.text else []
        out += [{"type": "function_call", "call_id": call_id(c, i), "name": c.name, "arguments": json.dumps(c.args)}
                for i, c in enumerate(turn.calls)]
        return out or [{"role": "assistant", "content": EMPTY_NOTE}]

    @staticmethod
    def _img(mime: str, data: bytes) -> dict:
        return {"type": "input_image", "image_url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}

    def _input(self, messages: list[dict]) -> list[dict]:
        out: list[dict] = []
        for m in messages:
            if m["role"] == "user":
                parts = ([{"type": "input_text", "text": m["text"]}] if m.get("text") else [])
                parts += [self._img(*i) for i in m.get("images", [])]
                out.append({"role": "user", "content": parts or [{"type": "input_text", "text": "(empty message)"}]})
            elif m["role"] == "assistant":
                out += self._replay(m["turn"])
            else:
                for n, (call, text, images) in enumerate(m["results"]):
                    output = ([*([{"type": "input_text", "text": text}] if text else []), *(self._img(*i) for i in images)]
                              if images else (text or "(no output)"))  # an empty input_text part is rejected
                    out.append({"type": "function_call_output", "call_id": call_id(call, n), "output": output})
        return out

    def complete(self, system, messages, tools=None, *, max_output_tokens=16384, json_output=False,
                 deadline=None) -> Turn:
        body: dict = {"model": self.model, "instructions": system + (JSON_NOTE if json_output else ""),
                      "input": self._input(messages),
                      "max_output_tokens": max(MIN_OUTPUT_TOKENS, max_output_tokens),  # the API's minimum is 16: lower is raised
                      "store": False, "include": ["reasoning.encrypted_content"]}
        if self.reasoning:
            body["reasoning"] = {"effort": self.reasoning}  # reasoning tokens count in usage.output_tokens
        if tools:
            body["tools"] = [{"type": "function", "name": t["name"], "description": t["description"],
                              "parameters": t["parameters"]} for t in tools]
        headers = {"Authorization": f"Bearer {self._key}"}
        data = self._post(f"{self.base_url}/responses", headers, body, timeout=self.timeout, retries=self.retries,
                          deadline=deadline, label=self.model, secret=self._key,
                          auth_message=rejected_key_message(self.info))
        if data.get("error"):
            raise ProviderError(f"{self.model}: {redact(str(data['error']), self._key)[:1500]}")
        if data.get("status") in ("failed", "cancelled", "queued", "in_progress"):  # not a finished reply
            raise ProviderError(f"{self.model}: the response is {data['status']}, not completed")
        output = data.get("output") or []
        text, calls = [], []
        for item in output:
            if item.get("type") == "message":
                text += [c.get("text", "") for c in item.get("content") or [] if c.get("type") == "output_text"]
            elif item.get("type") == "function_call":
                args, err = parse_arguments(item.get("arguments"))
                calls.append(ToolCall(item.get("name", ""), args, item.get("call_id"), err))
        u = data.get("usage") or {}
        reason = (data.get("incomplete_details") or {}).get("reason")
        stop = {"max_output_tokens": "MAX_TOKENS", "content_filter": "SAFETY"}.get(reason, (reason or "").upper()) \
            if data.get("status") == "incomplete" else "STOP"
        return Turn("".join(text), calls, u.get("input_tokens") or 0, u.get("output_tokens") or 0, stop, output)
