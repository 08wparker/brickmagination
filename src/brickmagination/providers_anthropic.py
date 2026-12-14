"""Anthropic Messages API adapter (REST via urllib, no SDK).

Request/response shapes follow platform.claude.com/docs (Messages API, tool use, vision, stop reasons, errors), checked
2026-12-12. Not run against the live API: unit-tested with a fake transport only.

Neutral stop reasons returned in Turn.stop_reason: "STOP" (end_turn, stop_sequence, tool_use, pause_turn), "MAX_TOKENS"
(max_tokens: the reply was cut off, usually while thinking), "REFUSAL", "CONTEXT_EXCEEDED", else the upper-cased value.
"""

from __future__ import annotations

import base64

from .providers import (EMPTY_NOTE, PROVIDERS, ApiKeyError, ProviderError, ToolCall, Turn, announce_server, call_id, check_base_url, load_endpoint,
                        missing_key_message, redact, rejected_key_message)
from .providers_http import Transport, post_json

API_VERSION = "2026-10-21"  # the anthropic-version header the current docs tell non-SDK callers to send
DEFAULT_BASE_URL = "https://api.anthropic.com"
JSON_NOTE = "\n\nReply with a single JSON object and nothing else (no code fence, no commentary)."
STOPS = {"end_turn": "STOP", "stop_sequence": "STOP", "tool_use": "STOP", "pause_turn": "STOP", "max_tokens": "MAX_TOKENS",
         "refusal": "REFUSAL", "model_context_window_exceeded": "CONTEXT_EXCEEDED"}


def _image(mime: str, data: bytes) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": base64.b64encode(data).decode()}}


class Anthropic:
    def __init__(self, model: str, api_key: str | None = None, *, base_url: str | None = None, timeout: float = 900,
                 retries: int = 3, transport: Transport | None = None,
                 reasoning: str | None = None):
        info = PROVIDERS["anthropic"]
        self.model, self.reasoning = model, reasoning
        self._key, url = load_endpoint(info.key_env, info.base_url_env, api_key=api_key)
        if not self._key:
            raise ApiKeyError(missing_key_message(info))
        self.base_url = check_base_url(base_url or url or DEFAULT_BASE_URL)
        announce_server("anthropic", self.base_url, DEFAULT_BASE_URL)
        self.timeout, self.retries = timeout, retries
        self._post = transport or post_json

    # -- message conversion -------------------------------------------------
    @staticmethod
    def _assistant_blocks(turn) -> list[dict]:
        """Rebuild the reply's blocks for the next request: thinking blocks verbatim (their signature must survive),
        text and tool_use trimmed to the request fields. A reply with nothing but thinking (cut off) becomes a short note."""
        raw = turn.raw if isinstance(turn.raw, list) else []  # another provider's turn has a different shape
        out, thinking = [], []
        for b in raw:
            if not isinstance(b, dict):
                continue
            t = b.get("type")
            if t in ("thinking", "redacted_thinking"):
                thinking.append(b)
            elif t == "text" and b.get("text"):
                out.append({"type": "text", "text": b["text"]})
            elif t == "tool_use":
                out.append({"type": "tool_use", "id": b["id"], "name": b["name"], "input": b.get("input") or {}})
        if not out or (turn.calls and not any(b["type"] == "tool_use" for b in out)):  # foreign or cut off: rebuild from the text and calls, else a short note
            out = ([{"type": "text", "text": turn.text}] if turn.text else []) + [
                {"type": "tool_use", "id": call_id(c, i), "name": c.name, "input": c.args} for i, c in enumerate(turn.calls)]
            return out or [{"type": "text", "text": EMPTY_NOTE}]  # a truncated thinking block is not sent back
        return thinking + out

    def _messages(self, messages: list[dict]) -> list[dict]:
        out = []
        for m in messages:
            if m["role"] == "user":
                parts = [_image(*i) for i in m.get("images", [])]  # images first, as the vision docs recommend
                if m.get("text"):
                    parts.append({"type": "text", "text": m["text"]})
                if not parts:  # the API rejects an empty content list
                    parts = [{"type": "text", "text": "(empty message)"}]
                out.append({"role": "user", "content": parts})
            elif m["role"] == "assistant":
                out.append({"role": "assistant", "content": self._assistant_blocks(m["turn"])})
            else:  # tool results: one user message, every tool_result block, each holding its own text and images
                blocks = []
                for i, (call, text, images) in enumerate(m["results"]):
                    # an empty text block is rejected: with images and no text, send the images alone
                    content = ([{"type": "text", "text": text}] if text else []) + [_image(*i) for i in images] \
                        if images else (text or "(no output)")
                    blocks.append({"type": "tool_result", "tool_use_id": call_id(call, i), "content": content})
                out.append({"role": "user", "content": blocks})
        return out

    def complete(self, system, messages, tools=None, *, max_output_tokens=16384, json_output=False,
                 deadline=None) -> Turn:
        body: dict = {"model": self.model, "max_tokens": max_output_tokens,
                      "system": system + (JSON_NOTE if json_output else ""), "messages": self._messages(messages)}
        if self.reasoning:  # output_config.effort steers adaptive thinking; thinking tokens count in output_tokens
            body["output_config"] = {"effort": self.reasoning}
        if tools:
            body["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
                             for t in tools]
        data = self._post(f"{self.base_url}/v1/messages",
                          {"x-api-key": self._key, "anthropic-version": API_VERSION}, body,
                          timeout=self.timeout, retries=self.retries, deadline=deadline, label=self.model,
                          secret=self._key, auth_message=rejected_key_message(PROVIDERS["anthropic"]))
        if data.get("type") == "error":  # an error object in a 200 reply (HTTP errors are raised by the transport)
            err = data.get("error")
            msg = err.get("message") if isinstance(err, dict) else err
            raise ProviderError(f"{self.model}: {redact(str(msg), self._key)[:1500]}")
        content = data.get("content") or []
        text = "".join(b.get("text", "") for b in content if b.get("type") == "text")
        calls = [ToolCall(b["name"], b.get("input") or {}, b.get("id")) for b in content if b.get("type") == "tool_use"]
        u = data.get("usage") or {}
        # input_tokens adds cache reads and writes at the full input price: a deliberately high estimate of cached prompts
        tin = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        sr = data.get("stop_reason") or ""
        return Turn(text, calls, tin, u.get("output_tokens") or 0, STOPS.get(sr, sr.upper()), content)
