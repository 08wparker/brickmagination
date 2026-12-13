"""OpenAI Chat Completions adapter, also used for any OpenAI-compatible endpoint (REST via urllib, no SDK).

Shapes follow developers.openai.com (Chat Completions: function tools, tool messages, image_url parts, usage,
finish_reason), checked 2026-12-12. Not run against a live endpoint: unit-tested with a fake transport only.

Chat Completions is used, not the Responses API, because it is the one shape local servers and routers implement.
Neutral stop reasons returned in Turn.stop_reason: "STOP" (stop, tool_calls, function_call), "MAX_TOKENS" (length),
"SAFETY" (content_filter), else the upper-cased value.
"""

from __future__ import annotations

import base64
import json

from .providers import (PROVIDERS, ApiKeyError, ProviderError, ToolCall, Turn, load_var, missing_key_message,
                        rejected_key_message)
from .providers_http import Transport, post_json

DEFAULT_BASE_URL = "https://api.openai.com/v1"
JSON_NOTE = "\n\nReply with a single JSON object and nothing else (no code fence, no commentary)."
EMPTY_NOTE = "(no output: the reply hit the output limit before producing anything)"
STOPS = {"stop": "STOP", "tool_calls": "STOP", "function_call": "STOP", "length": "MAX_TOKENS", "content_filter": "SAFETY"}


def _image_part(mime: str, data: bytes) -> dict:
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}}


class OpenAI:
    provider = "openai"
    token_param = "max_completion_tokens"  # max_tokens is deprecated for OpenAI itself
    sends_reasoning = True  # reasoning_effort; a generic OpenAI-compatible server may reject it, so it never gets one

    def __init__(self, model: str, api_key: str | None = None, *, base_url: str | None = None, timeout: float = 900,
                 retries: int = 3, transport: Transport | None = None,
                 reasoning: str | None = None):
        info = PROVIDERS[self.provider]
        self.info, self.model = info, model
        self.reasoning = reasoning if self.sends_reasoning else None
        self._key = api_key or load_var(info.key_env)
        self.base_url = (base_url or load_var(info.base_url_env) or DEFAULT_BASE_URL).rstrip("/")
        if not self._key and self.provider == "openai":
            raise ApiKeyError(missing_key_message(info))
        self.timeout, self.retries = timeout, retries
        self._post = transport or post_json

    # -- message conversion -------------------------------------------------
    def _messages(self, system: str, messages: list[dict]) -> list[dict]:
        out: list[dict] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "user":
                imgs = m.get("images", [])
                if imgs:
                    out.append({"role": "user", "content": [{"type": "text", "text": m.get("text") or ""},
                                                            *(_image_part(*i) for i in imgs)]})
                else:
                    out.append({"role": "user", "content": m.get("text") or ""})
            elif m["role"] == "assistant":
                raw = m["turn"].raw or {}
                msg: dict = {"role": "assistant", "content": raw.get("content") or None}
                if raw.get("tool_calls"):
                    msg["tool_calls"] = [{"id": c["id"], "type": "function",
                                          "function": {"name": c["function"]["name"],
                                                       "arguments": c["function"]["arguments"]}}
                                         for c in raw["tool_calls"]]
                elif not msg["content"]:
                    msg["content"] = EMPTY_NOTE  # a cut-off reply with nothing in it
                out.append(msg)
            else:  # tool results: a tool message per call, then one user message carrying every image
                extra: list[dict] = []
                for call, text, images in m["results"]:
                    out.append({"role": "tool", "tool_call_id": call.id, "content": text})
                    if images:
                        extra += [{"type": "text", "text": f"(image from {call.name})"}, *(_image_part(*i) for i in images)]
                if extra:  # tool messages are text; the images go in a user message right after them
                    out.append({"role": "user", "content": extra})
        return out

    def complete(self, system, messages, tools=None, *, max_output_tokens=16384, json_output=False,
                 deadline=None) -> Turn:
        body: dict = {"model": self.model, self.token_param: max_output_tokens,
                      "messages": self._messages(system + (JSON_NOTE if json_output else ""), messages)}
        if self.reasoning:
            body["reasoning_effort"] = self.reasoning  # reasoning tokens are inside completion_tokens
        if tools:
            body["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                               "parameters": t["parameters"]}} for t in tools]
        headers = {"Authorization": f"Bearer {self._key}"} if self._key else {}
        data = self._post(f"{self.base_url}/chat/completions", headers, body, timeout=self.timeout,
                          retries=self.retries, deadline=deadline, label=self.model, secret=self._key,
                          auth_message=rejected_key_message(self.info))
        if data.get("error") and not data.get("choices"):
            raise ProviderError(f"{self.model}: {str(data['error'])[:1500]}")
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        calls, raw_calls = [], []
        for c in msg.get("tool_calls") or []:
            fn = c.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(fn.get("name", ""), args if isinstance(args, dict) else {}, c.get("id")))
            raw_calls.append({"id": c.get("id"), "function": {"name": fn.get("name", ""),
                                                              "arguments": fn.get("arguments") or "{}"}})
        text = msg.get("content") or ""
        u = data.get("usage") or {}
        fr = choice.get("finish_reason") or ""
        return Turn(text, calls, u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0,
                    STOPS.get(fr, fr.upper()), {"content": text, "tool_calls": raw_calls})


class OpenAICompatible(OpenAI):
    """Any server that speaks Chat Completions at OPENAI_BASE_URL (a local server, a router). The key is optional."""
    provider = "openai-compatible"
    token_param = "max_tokens"  # the older name, which local servers and routers implement
    sends_reasoning = False

    def __init__(self, model: str, api_key: str | None = None, *, base_url: str | None = None, **kw):
        info = PROVIDERS[self.provider]
        if not (base_url or load_var(info.base_url_env)):
            raise ApiKeyError(f"openai-compatible needs a base URL: set {info.base_url_env} (in the environment or .env) "
                              "to the server's address, e.g. http://localhost:8000/v1. Also set OPENAI_API_KEY if it "
                              "needs a key.")
        super().__init__(model, api_key, base_url=base_url, **kw)


class Fireworks(OpenAICompatible):
    """Fireworks serverless (docs.fireworks.ai): Chat Completions at https://api.fireworks.ai/inference/v1, key
    FIREWORKS_API_KEY. A bare name such as kimi-k3 means accounts/fireworks/models/kimi-k3. Not yet run live."""
    provider = "fireworks"
    BASE_URL = "https://api.fireworks.ai/inference/v1"

    def __init__(self, model: str, api_key: str | None = None, *, base_url: str | None = None, **kw):
        info = PROVIDERS[self.provider]
        key = api_key or load_var(info.key_env)
        if not key:
            raise ApiKeyError(missing_key_message(info))
        model = model if "/" in model else f"accounts/fireworks/models/{model}"
        OpenAI.__init__(self, model, key, base_url=base_url or self.BASE_URL, **kw)
