"""One small LLM interface plus a Gemini adapter (REST via urllib, no dependencies).

Messages are provider-neutral dicts:
  {"role": "user", "text": str, "images": [(mime, bytes), ...]}
  {"role": "assistant", "turn": Turn}                       # the Turn returned by complete()
  {"role": "tool", "results": [(ToolCall, text, [(mime, bytes), ...]), ...]}
Tools are {"name", "description", "parameters": <JSON schema object>}.

The API key is read from the environment or the repo's git-ignored .env. It is only ever held in memory and
sent in the x-goog-api-key header: it is never printed, logged or written.
"""

from __future__ import annotations

import base64
import importlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

# USD per 1M tokens (input, output incl. thinking), standard paid tier, from ai.google.dev/gemini-api/docs/pricing
# on 2026-12-12. The pricing page also says Gemini 4 input is billed at 1.25x the tier base rate: estimate_cost
# leaves it out by default (list price); the run caps use INPUT_MULT so the estimate errs high.
PRICES = {
    "gemini-4-argon": (4.0, 20.0),  # deprecated, routes to carbon from 2026-12-15
    "gemini-4-carbon": (4.0, 20.0),
    "gemini-4-hydrogen": (1.5, 7.5),
    "gemini-4-neon": (3.0, 15.0),
    # Anthropic, from platform.claude.com/docs/en/models/overview on 2026-12-12 (no input multiplier). Haiku 5.5 is
    # listed there only as "from $0.10 / $0.50", so it is left out on purpose; no OpenAI price was verified either.
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    # OpenAI standard rates for prompts up to 272K input tokens (above that: 2x input, 1.5x output), from the model pages
    # and changelog on developers.openai.com, 2026-12-12. Not found, so left out: gpt-6.2-sol, gpt-6.3-astra, gpt-6-astra.
    # Fireworks serverless Standard rates (docs.fireworks.ai/serverless/pricing, 2026-12-12), keyed by the last part of the
    # model path (accounts/fireworks/models/<this>). Open-weight models: input is multiplied by nothing.
    "kimi-k3": (3.0, 15.0),
    "qwen3p8-max": (2.0, 6.0),
    "deepseek-v4p1-flash": (0.30, 1.20),
    "glm-5p3-flash": (0.15, 0.50),
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6-sol": (2.0, 10.0),
    "gpt-6.1-sol": (2.0, 10.0),
    "gpt-6.1-terra": (1.0, 5.0),
    "gpt-6.2-astra": (8.0, 40.0),
    "gpt-5.5": (5.0, 30.0),
    "gpt-5.5-pro": (30.0, 180.0),
}


INPUT_MULT = 1.25


def estimate_cost(model: str, input_tokens: int, output_tokens: int, input_mult: float = 1.0) -> float | None:
    """USD estimate, or None for a model with no known price. `model` may be `provider:model`."""
    info, name = _lenient(model)
    key = name.rsplit("/", 1)[-1] if info is not None and info.name == "fireworks" else name
    if key not in PRICES or (info is not None and not info.price_known):
        return None
    pin, pout = PRICES[key]
    return round((input_tokens * pin * input_mult + output_tokens * pout) / 1e6, 4)


class ProviderError(RuntimeError):
    pass


KEY_URL = "https://aistudio.google.com/apikey"


class ApiKeyError(ProviderError):
    """The Gemini key is missing or was rejected. The message is meant to be shown to the user as is (no traceback)."""


MISSING_KEY_MESSAGE = (
    "No Gemini API key found.\n"
    "  brickmagination needs the variable GEMINI_API_KEY, set in the environment or in a file named .env\n"
    "  (in the folder you run brickmagination from, or in the project folder). Copy .env.example to .env and fill it in.\n"
    f"  Get a key at {KEY_URL} (gemini-4-neon needs a paid, billing-enabled key).\n"
    "  Run `brickmagination doctor` to check the rest of your setup."
)
REJECTED_KEY_MESSAGE = (
    "Google rejected the Gemini API key (GEMINI_API_KEY from the environment or the .env file).\n"
    f"  Check that it is copied in full and not expired or revoked: {KEY_URL}\n"
    "  A shell variable overrides the .env file, so also check `echo \"${GEMINI_API_KEY:+set}\"` for a stale one.\n"
    "  Run `brickmagination doctor` to check the rest of your setup."
)
FREE_TIER_NOTE = (" This looks like a free-tier key; gemini-4-neon needs a paid, billing-enabled key "
                  "(gemini-4-hydrogen has a free tier).")


@dataclass
class ToolCall:
    name: str
    args: dict
    id: str | None = None


@dataclass
class Turn:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0  # includes thinking tokens, as billed
    stop_reason: str = ""
    raw: Any = None  # provider-native content, echoed back verbatim on the next request


class Provider(Protocol):
    model: str

    def complete(self, system: str, messages: list[dict], tools: list[dict] | None = None, *,
                 max_output_tokens: int = 16384, json_output: bool = False, deadline: float | None = None) -> Turn: ...


def env_files() -> list[Path]:
    """Where a .env file is looked for: the folder brickmagination is run from, then the project folder."""
    out = []
    for f in (Path.cwd() / ".env", ENV_FILE):
        if f not in out:
            out.append(f)
    return out


def key_source(env_file: Path | None = None) -> str | None:
    """Where a non-empty GEMINI_API_KEY comes from: "environment", the path of a .env file, or None. Never the value."""
    if os.environ.get("GEMINI_API_KEY"):
        return "environment"
    for f in [env_file] if env_file else env_files():
        if _read_env_key(f):
            return str(f)
    return None


def _read_env_key(f: Path, var: str = "GEMINI_API_KEY") -> str:
    try:
        lines = f.read_text().splitlines()
    except OSError:
        return ""
    for line in lines:
        name, _, value = line.strip().partition("=")
        if name.strip() == var and value.strip().strip("'\""):
            return value.strip().strip("'\"")
    return ""


def load_var(var: str) -> str:
    """A setting from the environment, else from a .env file (see env_files). "" if unset. Used by the other adapters."""
    if not var:
        return ""
    return os.environ.get(var) or next((v for v in (_read_env_key(f, var) for f in env_files()) if v), "")


def load_key(env_file: Path | None = None) -> str:
    key = os.environ.get("GEMINI_API_KEY")
    for f in [] if key else ([env_file] if env_file else env_files()):
        key = _read_env_key(f)
        if key:
            break
    if not key:
        raise ApiKeyError(MISSING_KEY_MESSAGE)
    return key


def _inline(mime: str, data: bytes) -> dict:
    return {"inlineData": {"mimeType": mime, "data": base64.b64encode(data).decode()}}


class Gemini:
    def __init__(self, model: str, api_key: str | None = None, *, thinking_level: str | None = None,
                 timeout: float = 900, retries: int = 3, reasoning: str | None = None):
        self.model = model
        self._key = api_key or load_key()
        self.thinking_level = thinking_level or reasoning  # --reasoning low|medium|high is Gemini's thinkingLevel
        self.timeout, self.retries = timeout, retries

    # -- message conversion -------------------------------------------------
    def _contents(self, messages: list[dict]) -> list[dict]:
        out = []
        for m in messages:
            if m["role"] == "user":
                parts = [{"text": m["text"]}] if m.get("text") else []
                parts += [_inline(*img) for img in m.get("images", [])]
                out.append({"role": "user", "parts": parts})
            elif m["role"] == "assistant":
                out.append(m["turn"].raw)  # verbatim, so thought signatures survive
            else:  # tool results: all function responses first, then any images
                parts, extra = [], []
                for call, text, images in m["results"]:
                    fr = {"name": call.name, "response": {"result": text}}
                    if call.id:
                        fr["id"] = call.id
                    parts.append({"functionResponse": fr})
                    extra += [{"text": f"(image from {call.name})"}] * bool(images) + [_inline(*i) for i in images]
                out.append({"role": "user", "parts": parts + extra})
        return out

    def _post(self, body: dict, deadline: float | None = None) -> dict:
        """POST with retries. With a deadline (time.time() value) each attempt's timeout is capped to the time
        left (at least 60 s) and no retry is started past it."""
        req = urllib.request.Request(
            f"{BASE_URL}/models/{self.model}:generateContent",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": self._key},
        )
        last = ""
        for attempt in range(self.retries + 1):
            timeout = self.timeout if deadline is None else max(60, min(self.timeout, deadline - time.time()))
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                last = f"HTTP {e.code}: {e.read().decode(errors='replace')[:1500]}"
                if e.code in (400, 401, 403) and ("API key" in last or "API_KEY_INVALID" in last or e.code == 401):
                    raise ApiKeyError(REJECTED_KEY_MESSAGE) from None
                if "limit: 0" in last and self.model != "gemini-4-hydrogen":
                    last += FREE_TIER_NOTE
                if e.code not in (429, 500, 502, 503, 504) or "limit: 0" in last:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = f"network error: {e}"
            if deadline is not None and time.time() + 2 * 2**attempt >= deadline:
                last += " (wall-clock deadline reached, not retrying)"
                break
            time.sleep(2 * 2**attempt)
        raise ProviderError(f"{self.model}: {last.replace(self._key, '***')}")

    def complete(self, system, messages, tools=None, *, max_output_tokens=16384, json_output=False,
                 deadline=None) -> Turn:
        gen: dict = {"maxOutputTokens": max_output_tokens}
        if json_output:
            gen["responseMimeType"] = "application/json"
        if self.thinking_level:
            gen["thinkingConfig"] = {"thinkingLevel": self.thinking_level}
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": self._contents(messages),
                "generationConfig": gen}
        if tools:
            body["tools"] = [{"functionDeclarations": tools}]
        data = self._post(body, deadline)
        cand = (data.get("candidates") or [{}])[0]
        content = cand.get("content") or {"role": "model", "parts": []}
        content.setdefault("role", "model")
        content.setdefault("parts", [])
        text, calls = [], []
        for p in content["parts"]:
            if p.get("thought"):
                continue
            if "text" in p:
                text.append(p["text"])
            if "functionCall" in p:
                fc = p["functionCall"]
                calls.append(ToolCall(fc["name"], fc.get("args") or {}, fc.get("id")))
        u = data.get("usageMetadata", {})
        out_tokens = u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
        stop = cand.get("finishReason") or (f"blocked: {data['promptFeedback']}" if "promptFeedback" in data else "")
        return Turn("".join(text), calls, u.get("promptTokenCount", 0), out_tokens, stop, content)


# --- model naming, registry and per-provider rules --------------------------------------------------------------
@dataclass(frozen=True)
class ProviderInfo:
    name: str
    adapter: str  # "module:Class", imported on first use so an adapter's file is only loaded when it is chosen
    label: str
    key_env: str
    key_url: str
    base_url_env: str | None = None
    input_mult: float = 1.0  # extra factor on input tokens when estimating the cost caps (Gemini 4: 1.25x)
    call_tokens: int = 32768  # default output tokens per model call (thinking included)
    call_limit: int | None = None  # the model's own per-call maximum, where it was verified
    price_known: bool = True  # False: cost is unknowable (router/local server), so the token cap applies


PROVIDERS: dict[str, ProviderInfo] = {p.name: p for p in (
    ProviderInfo("gemini", "brickmagination.providers:Gemini", "Gemini", "GEMINI_API_KEY", KEY_URL,
                 input_mult=INPUT_MULT, call_limit=65536),
    ProviderInfo("anthropic", "brickmagination.providers_anthropic:Anthropic", "Anthropic", "ANTHROPIC_API_KEY",
                 "https://platform.claude.com/settings/keys", "ANTHROPIC_BASE_URL", call_limit=128000),
    ProviderInfo("openai", "brickmagination.providers_openai:OpenAI", "OpenAI", "OPENAI_API_KEY",
                 "https://platform.openai.com/api-keys", "OPENAI_BASE_URL", call_tokens=16384),
    ProviderInfo("openai-compatible", "brickmagination.providers_openai:OpenAICompatible", "OpenAI-compatible endpoint",
                 "OPENAI_API_KEY", "your endpoint's provider", "OPENAI_BASE_URL", call_tokens=16384, price_known=False),
    ProviderInfo("fireworks", "brickmagination.providers_openai:Fireworks", "Fireworks", "FIREWORKS_API_KEY",
                 "https://app.fireworks.ai/settings/users/api-keys", None, call_tokens=65536),  # docs: max_tokens may be up to the context window; thinking models need room
)}
REASONING_LEVELS = ("low", "medium", "high")  # the neutral --reasoning flag; each adapter maps it
BARE_PREFIXES = (("gemini-", "gemini"), ("claude-", "anthropic"))  # plus gpt-* and o<digit>* -> openai


def provider_for(model: str) -> tuple[str, str]:
    """(provider name, model id) from `provider:model` or a bare name. Raises ProviderError when it cannot tell."""
    head, sep, rest = model.partition(":")
    if sep and head in PROVIDERS:
        if not rest:
            raise ProviderError(f"model {model!r} has no model name after the provider")
        return head, rest
    for prefix, prov in BARE_PREFIXES:
        if model.startswith(prefix):
            return prov, model
    if model.startswith("gpt-") or (len(model) > 1 and model[0] == "o" and model[1].isdigit()):
        return "openai", model
    known = ", ".join(PROVIDERS)
    if sep:
        raise ProviderError(f"unknown provider {head!r} in {model!r}. Known providers: {known}. (A model id that itself "
                            f"contains a colon needs a prefix, e.g. openai-compatible:{model}.)")
    raise ProviderError(f"cannot tell which provider serves {model!r}. Write it as provider:model with one of: {known} "
                        "(for example anthropic:claude-opus-5-5, or openai-compatible:<id> with OPENAI_BASE_URL set).")


def _lenient(model: str) -> tuple[ProviderInfo | None, str]:
    try:
        prov, name = provider_for(model)
        return PROVIDERS[prov], name
    except ProviderError:
        return None, model


def cap_mult(model: str) -> float:
    """Factor on input tokens for cost caps and cap-basis estimates (the provider's rule; 1.0 when unknown)."""
    info, _ = _lenient(model)
    return info.input_mult if info else 1.0


def default_call_tokens(model: str) -> int:
    info, _ = _lenient(model)
    return info.call_tokens if info else 32768


def call_token_limit(model: str) -> int | None:
    """The model's own maximum output tokens per call where known, else None."""
    info, _ = _lenient(model)
    return info.call_limit if info else None


def missing_key_message(info: ProviderInfo) -> str:
    if info.name == "gemini":
        return MISSING_KEY_MESSAGE
    extra = (f"\n  For a hosted router or local server also set {info.base_url_env} to its base URL." if info.name == "openai-compatible" else "")
    return (f"No {info.label} API key found.\n"
            f"  brickmagination needs the variable {info.key_env}, set in the environment or in a file named .env\n"
            "  (in the folder you run brickmagination from, or in the project folder)."
            f"{extra}\n  Get a key at {info.key_url}.\n  Run `brickmagination doctor` to check the rest of your setup.")


def rejected_key_message(info: ProviderInfo) -> str:
    if info.name == "gemini":
        return REJECTED_KEY_MESSAGE
    return (f"{info.label} rejected the API key ({info.key_env} from the environment or the .env file).\n"
            "  Check that it is copied in full and not expired or revoked. A shell variable overrides the .env file.\n"
            "  Run `brickmagination doctor` to check the rest of your setup.")


def safe_model(model: str) -> str:
    """The model spec as a folder-name piece (no colon or slash)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", model).strip("-")


def make_provider(model: str, **kw) -> Provider:
    prov, name = provider_for(model)
    info = PROVIDERS[prov]
    mod, _, cls = info.adapter.partition(":")
    if prov == "openai" and name.startswith("gpt-6"):  # the GPT-6 models need the Responses API for tool calling
        mod, cls = "brickmagination.providers_openai_responses", "OpenAIResponses"
    return getattr(importlib.import_module(mod), cls)(name, **kw)
