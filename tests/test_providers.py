"""Provider adapters and model routing, with a fake HTTP layer: no network, no real keys."""

import base64
import io
import json
import urllib.error

import pytest

from brickmagination import providers, providers_http
from brickmagination.providers import (ApiKeyError, Gemini, ProviderError, ToolCall, call_token_limit, cap_mult,
                                 default_call_tokens, estimate_cost, make_provider, provider_for, safe_model)
from brickmagination.providers_anthropic import Anthropic
from brickmagination.providers_openai import Fireworks, OpenAI, OpenAICompatible
from brickmagination.providers_openai_responses import OpenAIResponses

PNG = b"\x89PNG-reference"
RENDER = b"\x89PNG-render"
B64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
TOOLS = [{"name": "view", "description": "render", "parameters": {"type": "object", "properties": {}, "required": []}}]


class FakeNet:
    """Stands in for the HTTP layer: records (url, headers, body) and returns the queued replies."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, url, headers, body, **kw):
        self.calls.append((url, headers, body))
        return self.replies.pop(0)

    @property
    def body(self):
        return self.calls[-1][2]


def conversation(turn):
    """Neutral conversation: user (text + reference image), the assistant turn with a tool call, then the tool result
    carrying a rendered PNG."""
    call = turn.calls[0]
    return [{"role": "user", "text": "build a house", "images": [("image/png", PNG)]},
            {"role": "assistant", "turn": turn},
            {"role": "tool", "results": [(call, "ok: 12 parts", [("image/png", RENDER)])]}]


# ---------------------------------------------------------------- Anthropic
A_TOOL_REPLY = {"type": "message", "role": "assistant", "stop_reason": "tool_use",
                "content": [{"type": "thinking", "thinking": "hmm", "signature": "SIG123"},
                            {"type": "text", "text": "Let me look."},
                            {"type": "tool_use", "id": "toolu_1", "name": "view", "input": {"angles": ["home"]}}],
                "usage": {"input_tokens": 100, "output_tokens": 50, "cache_read_input_tokens": 20}}


def test_anthropic_request_and_parse():
    net = FakeNet(A_TOOL_REPLY, {"content": [{"type": "text", "text": "done"}], "stop_reason": "end_turn",
                                 "usage": {"input_tokens": 5, "output_tokens": 2}})
    a = Anthropic("claude-opus-5-5", "sk-ant-SECRET", transport=net)
    t1 = a.complete("SYS", [{"role": "user", "text": "build a house", "images": [("image/png", PNG)]}], TOOLS,
                    max_output_tokens=4096)
    url, headers, body = net.calls[0]
    assert url == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == "sk-ant-SECRET" and headers["anthropic-version"] == "2026-10-21"
    assert body["model"] == "claude-opus-5-5" and body["max_tokens"] == 4096 and body["system"] == "SYS"
    assert body["tools"] == [{"name": "view", "description": "render", "input_schema": TOOLS[0]["parameters"]}]
    assert body["messages"][0]["content"] == [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": B64(PNG)}},
        {"type": "text", "text": "build a house"}]
    # response parsing
    assert t1.text == "Let me look." and t1.calls == [ToolCall("view", {"angles": ["home"]}, "toolu_1")]
    assert (t1.input_tokens, t1.output_tokens, t1.stop_reason) == (120, 50, "STOP")
    # next request: tool call echoed (thinking signature kept), tool result with an image
    t2 = a.complete("SYS", conversation(t1), TOOLS)
    msgs = net.body["messages"]
    assert msgs[1] == {"role": "assistant", "content": [
        {"type": "thinking", "thinking": "hmm", "signature": "SIG123"}, {"type": "text", "text": "Let me look."},
        {"type": "tool_use", "id": "toolu_1", "name": "view", "input": {"angles": ["home"]}}]}
    assert msgs[2] == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": [
        {"type": "text", "text": "ok: 12 parts"},
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": B64(RENDER)}}]}]}
    assert t2.text == "done" and not t2.calls


def test_anthropic_truncated_reply_maps_to_max_tokens_and_is_replayable():
    cut = {"content": [{"type": "thinking", "thinking": "long...", "signature": "S"}], "stop_reason": "max_tokens",
           "usage": {"input_tokens": 10, "output_tokens": 4096}}
    net = FakeNet(cut, {"content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn", "usage": {}})
    a = Anthropic("claude-sonnet-5-5", "k", transport=net)
    t = a.complete("S", [{"role": "user", "text": "go", "images": []}], TOOLS)
    assert t.stop_reason == "MAX_TOKENS" and not t.calls and t.output_tokens == 4096
    a.complete("S", [{"role": "user", "text": "go", "images": []}, {"role": "assistant", "turn": t},
                     {"role": "user", "text": "use the tools", "images": []}], TOOLS)
    sent = net.body["messages"][1]
    assert sent["role"] == "assistant" and len(sent["content"]) == 1 and sent["content"][0]["type"] == "text"
    assert sent["content"][0]["text"]  # never an empty assistant message, and the cut-off thinking is not sent back


def test_anthropic_other_stop_reasons_and_json_output():
    for native, neutral in [("end_turn", "STOP"), ("refusal", "REFUSAL"), ("pause_turn", "STOP"),
                            ("model_context_window_exceeded", "CONTEXT_EXCEEDED"), ("weird", "WEIRD")]:
        net = FakeNet({"content": [], "stop_reason": native, "usage": {}})
        t = Anthropic("claude-haiku-5-5", "k", transport=net).complete("S", [{"role": "user", "text": "x"}], json_output=True)
        assert t.stop_reason == neutral
        assert "JSON" in net.body["system"] and "tools" not in net.body


def test_anthropic_base_url_from_env(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://proxy.example/")
    net = FakeNet({"content": [], "usage": {}})
    Anthropic("claude-opus-5-5", "k", transport=net).complete("S", [{"role": "user", "text": "x"}])
    assert net.calls[0][0] == "https://proxy.example/v1/messages"


# ---------------------------------------------------------------- OpenAI and compatible
O_TOOL_REPLY = {"choices": [{"finish_reason": "tool_calls", "message": {
    "role": "assistant", "content": "Looking.", "refusal": None,
    "tool_calls": [{"id": "call_1", "type": "function",
                    "function": {"name": "view", "arguments": "{\"angles\": [\"home\"]}"}}]}}],
    "usage": {"prompt_tokens": 90, "completion_tokens": 30, "completion_tokens_details": {"reasoning_tokens": 10}}}


def test_openai_request_and_parse():
    net = FakeNet(O_TOOL_REPLY, {"choices": [{"finish_reason": "stop", "message": {"content": "done"}}], "usage": {}})
    o = OpenAI("gpt-x", "sk-SECRET", transport=net)
    t1 = o.complete("SYS", [{"role": "user", "text": "build a house", "images": [("image/png", PNG)]}], TOOLS,
                    max_output_tokens=2048)
    url, headers, body = net.calls[0]
    assert url == "https://api.openai.com/v1/chat/completions" and headers == {"Authorization": "Bearer sk-SECRET"}
    assert body["model"] == "gpt-x" and body["max_completion_tokens"] == 2048 and "max_tokens" not in body
    assert body["tools"] == [{"type": "function", "function": {"name": "view", "description": "render",
                                                                "parameters": TOOLS[0]["parameters"]}}]
    assert body["messages"][0] == {"role": "system", "content": "SYS"}
    assert body["messages"][1]["content"] == [
        {"type": "text", "text": "build a house"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + B64(PNG)}}]
    assert t1.text == "Looking." and t1.calls == [ToolCall("view", {"angles": ["home"]}, "call_1")]
    assert (t1.input_tokens, t1.output_tokens, t1.stop_reason) == (90, 30, "STOP")
    t2 = o.complete("SYS", conversation(t1), TOOLS)
    msgs = net.body["messages"]
    assert msgs[2] == {"role": "assistant", "content": "Looking.", "tool_calls": [
        {"id": "call_1", "type": "function", "function": {"name": "view", "arguments": "{\"angles\": [\"home\"]}"}}]}
    assert msgs[3] == {"role": "tool", "tool_call_id": "call_1", "content": "ok: 12 parts"}
    assert msgs[4]["role"] == "user" and {"type": "image_url", "image_url": {"url": "data:image/png;base64," + B64(RENDER)}} in msgs[4]["content"]
    assert t2.text == "done"


def test_openai_truncated_reply_and_bad_arguments():
    net = FakeNet({"choices": [{"finish_reason": "length", "message": {"content": None}}],
                   "usage": {"prompt_tokens": 7, "completion_tokens": 2048}},
                  {"choices": [{"finish_reason": "stop", "message": {"content": "x"}}]},
                  {"choices": [{"finish_reason": "tool_calls", "message": {"content": None, "tool_calls": [
                      {"id": "c", "type": "function", "function": {"name": "view", "arguments": "{not json"}}]}}]})
    o = OpenAI("gpt-x", "k", transport=net)
    t = o.complete("S", [{"role": "user", "text": "go"}], TOOLS)
    assert t.stop_reason == "MAX_TOKENS" and not t.calls and t.output_tokens == 2048
    o.complete("S", [{"role": "user", "text": "go"}, {"role": "assistant", "turn": t}, {"role": "user", "text": "tools"}])
    assert net.body["messages"][2]["content"]  # not an empty assistant message
    t3 = o.complete("S", [{"role": "user", "text": "go"}])
    assert t3.calls == [ToolCall("view", {}, "c")]


def test_openai_compatible_uses_base_url_max_tokens_and_optional_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:8000/v1/")
    monkeypatch.setattr(providers, "ENV_FILE", providers.Path("/nonexistent/.env"))
    monkeypatch.chdir("/")
    net = FakeNet({"choices": [{"finish_reason": "stop", "message": {"content": "hi"}}], "usage": {}})
    t = OpenAICompatible("my-local-model", transport=net).complete("S", [{"role": "user", "text": "x"}], max_output_tokens=99)
    url, headers, body = net.calls[0]
    assert url == "http://localhost:8000/v1/chat/completions" and headers == {} and body["max_tokens"] == 99
    assert "max_completion_tokens" not in body and t.text == "hi"


# ---------------------------------------------------------------- routing, keys, cost rules
@pytest.mark.parametrize("spec,want", [
    ("gemini:gemini-4-neon", ("gemini", "gemini-4-neon")), ("gemini-4-neon", ("gemini", "gemini-4-neon")),
    ("anthropic:claude-opus-5-5", ("anthropic", "claude-opus-5-5")), ("claude-sonnet-5-5", ("anthropic", "claude-sonnet-5-5")),
    ("openai:gpt-x", ("openai", "gpt-x")), ("gpt-5-mini", ("openai", "gpt-5-mini")), ("o3", ("openai", "o3")),
    ("openai-compatible:llama3:8b", ("openai-compatible", "llama3:8b")),
])
def test_routing(spec, want):
    assert provider_for(spec) == want


def test_unknown_provider_and_unknown_bare_name():
    with pytest.raises(ProviderError, match="unknown provider 'mistral'.*Known providers: gemini, anthropic, openai"):
        provider_for("mistral:large")
    with pytest.raises(ProviderError, match="cannot tell which provider.*provider:model"):
        provider_for("llama3")
    with pytest.raises(ProviderError, match="no model name"):
        provider_for("anthropic:")
    with pytest.raises(ProviderError, match="unknown provider"):
        make_provider("nope:model")


@pytest.fixture
def no_keys(monkeypatch, tmp_path):
    for v in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL", "FIREWORKS_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(providers, "ENV_FILE", tmp_path / "project" / ".env")
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize("spec,var,absent", [
    ("gemini:gemini-4-neon", "GEMINI_API_KEY", "ANTHROPIC_API_KEY"),
    ("anthropic:claude-opus-5-5", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"),
    ("claude-haiku-5-5", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"),
    ("openai:gpt-x", "OPENAI_API_KEY", "GEMINI_API_KEY"),
    ("openai-compatible:m", "OPENAI_BASE_URL", "GEMINI_API_KEY"),
    ("fireworks:kimi-k3", "FIREWORKS_API_KEY", "OPENAI_API_KEY"),
])
def test_missing_key_names_the_right_variable(no_keys, spec, var, absent):
    with pytest.raises(ApiKeyError) as e:
        make_provider(spec)
    assert var in str(e.value) and absent not in str(e.value)


def test_keys_come_from_env_and_make_provider_picks_the_adapter(no_keys, monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://x/v1")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    assert type(make_provider("anthropic:claude-opus-5-5")) is Anthropic
    assert type(make_provider("gpt-x")) is OpenAI and type(make_provider("openai:gpt-6.1-sol")) is OpenAIResponses
    assert type(make_provider("openai-compatible:m")) is OpenAICompatible
    g = make_provider("gemini:gemini-4-neon")
    assert type(g) is Gemini and g.model == "gemini-4-neon"
    # a .env file works for the other providers too
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    (tmp_path / ".env").write_text("ANTHROPIC_API_KEY='from-file'\n")
    assert make_provider("claude-opus-5-5")._key == "from-file"


def test_per_provider_cost_and_limits():
    assert estimate_cost("gemini:gemini-4-neon", 1_000_000, 0) == estimate_cost("gemini-4-neon", 1_000_000, 0) == 3.0
    assert estimate_cost("anthropic:claude-opus-5-5", 1_000_000, 1_000_000) == 24.0
    assert estimate_cost("claude-fable-5-2", 1_000_000, 0) == 8.0 and estimate_cost("claude-sonnet-5-5", 0, 1_000_000) == 10.0
    assert estimate_cost("openai:gpt-6.1-terra", 1_000_000, 1_000_000) == 6.0
    for unpriced in ("claude-haiku-5-5", "gpt-x", "gpt-6.2-sol", "openai-compatible:claude-opus-5-5", "fake-model", "bogus:thing"):
        assert estimate_cost(unpriced, 1, 1) is None
    assert cap_mult("gemini-4-neon") == 1.25 and cap_mult("claude-opus-5-5") == 1.0 and cap_mult("fake-model") == 1.0
    assert default_call_tokens("gemini-4-neon") == 32768 and default_call_tokens("gpt-x") == 16384
    assert call_token_limit("gemini:gemini-4-neon") == 65536 and call_token_limit("claude-opus-5-5") == 128000
    assert call_token_limit("gpt-x") is None
    assert default_call_tokens("fireworks:qwen3p8-max") == 65536 and default_call_tokens("fireworks:kimi-k3") == 65536
    assert safe_model("anthropic:claude-opus-5-5") == "anthropic-claude-opus-5-5"


# ---------------------------------------------------------------- shared HTTP helper
def _http_error(code, body):
    return urllib.error.HTTPError("http://x", code, "err", {}, io.BytesIO(body.encode()))


def test_post_json_retries_transient_and_hides_the_key(monkeypatch):
    seen = []

    def urlopen(req, timeout):
        seen.append(req.full_url)
        if len(seen) == 1:
            raise _http_error(529, "overloaded_error")
        return io.BytesIO(b'{"ok": true}')

    monkeypatch.setattr(providers_http.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(providers_http.time, "sleep", lambda s: None)
    assert providers_http.post_json("http://x", {}, {}, label="m") == {"ok": True} and len(seen) == 2

    def always_400(req, timeout):
        raise _http_error(400, "bad request with sk-SECRET inside")

    monkeypatch.setattr(providers_http.urllib.request, "urlopen", always_400)
    with pytest.raises(ProviderError) as e:
        providers_http.post_json("http://x", {}, {}, label="m", secret="sk-SECRET")
    assert "sk-SECRET" not in str(e.value) and "***" in str(e.value)


def test_post_json_401_is_a_key_error(monkeypatch):
    def urlopen(req, timeout):
        raise _http_error(401, '{"error": {"type": "authentication_error"}}')

    monkeypatch.setattr(providers_http.urllib.request, "urlopen", urlopen)
    with pytest.raises(ApiKeyError, match="ANTHROPIC_API_KEY"):
        providers_http.post_json("http://x", {}, {}, auth_message=providers.rejected_key_message(providers.PROVIDERS["anthropic"]))


# ---------------------------------------------------------------- --reasoning per provider
def test_reasoning_maps_to_each_providers_parameter(monkeypatch):
    # Anthropic: output_config.effort
    net = FakeNet({"content": [], "usage": {}})
    Anthropic("claude-opus-5-5", "k", transport=net, reasoning="high").complete("S", [{"role": "user", "text": "x"}])
    assert net.body["output_config"] == {"effort": "high"}
    net = FakeNet({"content": [], "usage": {}})
    Anthropic("claude-opus-5-5", "k", transport=net).complete("S", [{"role": "user", "text": "x"}])
    assert "output_config" not in net.body
    # OpenAI: reasoning_effort; an OpenAI-compatible server never gets it
    net = FakeNet({"choices": [{"message": {"content": "a"}}]})
    OpenAI("gpt-x", "k", transport=net, reasoning="low").complete("S", [{"role": "user", "text": "x"}])
    assert net.body["reasoning_effort"] == "low"
    monkeypatch.setenv("OPENAI_BASE_URL", "http://h/v1")
    net = FakeNet({"choices": [{"message": {"content": "a"}}]})
    OpenAICompatible("m", transport=net, reasoning="low").complete("S", [{"role": "user", "text": "x"}])
    assert "reasoning_effort" not in net.body
    # Gemini: generationConfig.thinkingConfig.thinkingLevel
    sent = {}

    def fake_post(self, body, deadline=None):
        sent.update(body)
        return {"candidates": [{"content": {"role": "model", "parts": [{"text": "a"}]}}]}

    monkeypatch.setattr(Gemini, "_post", fake_post)
    Gemini("gemini-4-neon", "k", reasoning="medium").complete("S", [{"role": "user", "text": "x", "images": []}])
    assert sent["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "medium"}
    sent.clear()
    Gemini("gemini-4-neon", "k").complete("S", [{"role": "user", "text": "x", "images": []}])
    assert "thinkingConfig" not in sent["generationConfig"]


def test_make_provider_passes_reasoning_and_run_records_it(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    assert make_provider("claude-opus-5-5", reasoning="low").reasoning == "low"


# ---------------------------------------------------------------- OpenAI Responses API (the `openai` provider)
R_TOOL_REPLY = {"status": "completed", "output": [
    {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "ENC"},
    {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Looking."}]},
    {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "view", "arguments": "{\"angles\": [\"home\"]}",
     "status": "completed"}],
    "usage": {"input_tokens": 90, "output_tokens": 40, "output_tokens_details": {"reasoning_tokens": 25}}}


def test_openai_responses_request_and_parse():
    net = FakeNet(R_TOOL_REPLY, {"status": "completed", "output": [
        {"type": "message", "content": [{"type": "output_text", "text": "done"}]}], "usage": {}})
    o = OpenAIResponses("gpt-6.1-sol", "sk-SECRET", transport=net, reasoning="medium")
    t1 = o.complete("SYS", [{"role": "user", "text": "build a house", "images": [("image/png", PNG)]}], TOOLS,
                    max_output_tokens=4096)
    url, headers, body = net.calls[0]
    assert url == "https://api.openai.com/v1/responses" and headers == {"Authorization": "Bearer sk-SECRET"}
    assert body["instructions"] == "SYS" and body["max_output_tokens"] == 4096 and body["store"] is False
    assert body["include"] == ["reasoning.encrypted_content"] and body["reasoning"] == {"effort": "medium"}
    assert body["tools"] == [{"type": "function", "name": "view", "description": "render",
                              "parameters": TOOLS[0]["parameters"]}]
    assert body["input"] == [{"role": "user", "content": [
        {"type": "input_text", "text": "build a house"},
        {"type": "input_image", "image_url": "data:image/png;base64," + B64(PNG)}]}]
    assert t1.text == "Looking." and t1.calls == [ToolCall("view", {"angles": ["home"]}, "call_1")]
    assert (t1.input_tokens, t1.output_tokens, t1.stop_reason) == (90, 40, "STOP")
    t2 = o.complete("SYS", conversation(t1), TOOLS)
    items = net.body["input"]
    assert items[1:4] == R_TOOL_REPLY["output"]  # reasoning item (encrypted), message and call replayed verbatim
    assert items[4] == {"type": "function_call_output", "call_id": "call_1", "output": [
        {"type": "input_text", "text": "ok: 12 parts"},
        {"type": "input_image", "image_url": "data:image/png;base64," + B64(RENDER)}]}
    assert t2.text == "done"


def test_openai_responses_truncated_reply():
    net = FakeNet({"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"},
                   "output": [{"type": "reasoning", "id": "rs", "summary": []}],
                   "usage": {"input_tokens": 5, "output_tokens": 4096}},
                  {"status": "completed", "output": [], "usage": {}})
    o = OpenAIResponses("gpt-6.1-sol", "k", transport=net)
    t = o.complete("S", [{"role": "user", "text": "go"}], TOOLS)
    assert t.stop_reason == "MAX_TOKENS" and not t.calls and t.output_tokens == 4096
    o.complete("S", [{"role": "user", "text": "go"}, {"role": "assistant", "turn": t},
                     {"role": "user", "text": "use the tools"}], TOOLS)
    assert net.body["input"][1]["role"] == "assistant" and net.body["input"][1]["content"]  # note, not the cut reasoning
    assert "reasoning" not in net.body and net.body["max_output_tokens"] == 16384


def test_fireworks_preset(monkeypatch):
    monkeypatch.setenv("FIREWORKS_API_KEY", "fw-SECRET")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    assert provider_for("fireworks:kimi-k3") == ("fireworks", "kimi-k3")
    net = FakeNet({"choices": [{"finish_reason": "stop", "message": {"content": "hi"}}], "usage": {}})
    f = Fireworks("kimi-k3", transport=net, reasoning="high")
    t = f.complete("S", [{"role": "user", "text": "x", "images": [("image/png", PNG)]}], TOOLS, max_output_tokens=99)
    url, headers, body = net.calls[0]
    assert url == "https://api.fireworks.ai/inference/v1/chat/completions" and headers == {"Authorization": "Bearer fw-SECRET"}
    assert body["model"] == "accounts/fireworks/models/kimi-k3" and body["max_tokens"] == 99
    assert "reasoning_effort" not in body and body["tools"][0]["function"]["name"] == "view" and t.text == "hi"
    # a full model path is kept, and the registry builds it
    assert make_provider("fireworks:accounts/fireworks/models/glm-5p3-flash").model == "accounts/fireworks/models/glm-5p3-flash"
    assert estimate_cost("fireworks:kimi-k3", 1_000_000, 1_000_000) == 18.0
    assert estimate_cost("fireworks:accounts/fireworks/models/kimi-k3", 1_000_000, 0) == 3.0
    assert estimate_cost("fireworks:some-unpriced-model", 1, 1) is None
