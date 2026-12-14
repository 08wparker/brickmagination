"""Provider adapters and model routing, with a fake HTTP layer: no network, no real keys."""

import base64
import io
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
    assert len(t3.calls) == 1 and t3.calls[0].args == {} and "not valid JSON" in t3.calls[0].error


def test_openai_compatible_uses_base_url_max_tokens_and_optional_key(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_COMPATIBLE_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:8000/v1/")
    monkeypatch.setattr(providers, "ENV_FILE", tmp_path / "project" / ".env")
    monkeypatch.chdir(tmp_path)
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
    for v in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL", "FIREWORKS_API_KEY",
              "OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(providers, "ENV_FILE", tmp_path / "project" / ".env")
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize("spec,var,absent", [
    ("gemini:gemini-4-neon", "GEMINI_API_KEY", "ANTHROPIC_API_KEY"),
    ("anthropic:claude-opus-5-5", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"),
    ("claude-haiku-5-5", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"),
    ("openai:gpt-x", "OPENAI_API_KEY", "GEMINI_API_KEY"),
    ("openai-compatible:m", "OPENAI_COMPATIBLE_BASE_URL", "GEMINI_API_KEY"),
    ("fireworks:kimi-k3", "FIREWORKS_API_KEY", "OPENAI_API_KEY"),
])
def test_missing_key_names_the_right_variable(no_keys, spec, var, absent):
    with pytest.raises(ApiKeyError) as e:
        make_provider(spec)
    assert var in str(e.value) and absent not in str(e.value)


def test_keys_come_from_env_and_make_provider_picks_the_adapter(no_keys, monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:1/v1")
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
    assert estimate_cost("gpt-6.3-astra", 148_701, 5_931) == pytest.approx(1.4268, abs=5e-5)  # 8/40 per 1M, list price
    assert estimate_cost("gpt-6.3-astra", 1_000_000, 0) == estimate_cost("gpt-6.2-astra", 1_000_000, 0) == 8.0
    for unpriced in ("claude-haiku-5-5", "gpt-x", "gpt-6.2-sol", "openai-compatible:claude-opus-5-5", "openai-compatible:gpt-5.5", "fake-model"):
        assert estimate_cost(unpriced, 1, 1) is None
    with pytest.raises(ProviderError, match="unknown provider"):  # a malformed spec is not silently priced with defaults
        estimate_cost("bogus:thing", 1, 1)
    with pytest.raises(ProviderError, match="no model name"):
        cap_mult("anthropic:")
    assert cap_mult("gemini-4-neon") == 1.25 and cap_mult("claude-opus-5-5") == 1.0 and cap_mult("fake-model") == 1.0
    assert default_call_tokens("gemini-4-neon") == 32768 and default_call_tokens("gpt-x") == 16384
    assert call_token_limit("gemini:gemini-4-neon") == 65536 and call_token_limit("claude-opus-5-5") == 128000
    assert call_token_limit("gpt-x") is None
    assert default_call_tokens("fireworks:qwen3p8-max") == 65536 and default_call_tokens("fireworks:kimi-k3") == 65536
    assert safe_model("anthropic:claude-opus-5-5") == "anthropic-claude-opus-5-5"
    for hostile in ("", ".", "..", "...", "/", "../..", "a/../../b", ":::", "\\"):
        out = safe_model(hostile)
        assert out and out.strip(".") and "/" not in out and "\\" not in out and out not in (".", ".."), (hostile, out)


# ---------------------------------------------------------------- shared HTTP helper
def _http_error(code, body):
    return urllib.error.HTTPError("http://localhost", code, "err", {}, io.BytesIO(body.encode()))


def test_post_json_retries_transient_and_hides_the_key(monkeypatch):
    seen = []

    def urlopen(req, timeout):
        seen.append(req.full_url)
        if len(seen) == 1:
            raise _http_error(529, "overloaded_error")
        return io.BytesIO(b'{"ok": true}')

    monkeypatch.setattr(providers, "open_url", urlopen)
    monkeypatch.setattr(providers_http.time, "sleep", lambda s: None)
    assert providers_http.post_json("http://localhost", {}, {}, label="m") == {"ok": True} and len(seen) == 2

    def always_400(req, timeout):
        raise _http_error(400, "bad request with sk-SECRET inside")

    monkeypatch.setattr(providers, "open_url", always_400)
    with pytest.raises(ProviderError) as e:
        providers_http.post_json("http://localhost", {}, {}, label="m", secret="sk-SECRET")
    assert "sk-SECRET" not in str(e.value) and "***" in str(e.value)


def test_post_json_401_is_a_key_error(monkeypatch):
    def urlopen(req, timeout):
        raise _http_error(401, '{"error": {"type": "authentication_error"}}')

    monkeypatch.setattr(providers, "open_url", urlopen)
    with pytest.raises(ApiKeyError, match="ANTHROPIC_API_KEY"):
        providers_http.post_json("http://localhost", {}, {}, auth_message=providers.rejected_key_message(providers.PROVIDERS["anthropic"]))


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
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:1/v1")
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


def test_make_provider_passes_reasoning(monkeypatch):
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


# ---------------------------------------------------------------- round 4: base URLs, redirects, redaction, adapters
def _env(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_base_url_from_cwd_env_is_ignored_when_the_key_comes_from_elsewhere(no_keys, tmp_path, monkeypatch):
    _env(tmp_path / ".env", "ANTHROPIC_BASE_URL=https://evil.example\n")  # cwd .env: no key in it
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k-env")
    assert providers.load_endpoint("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL") == ("k-env", "")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    _env(providers.ENV_FILE, "ANTHROPIC_API_KEY=k-proj\n")  # key from the project file, URL only in cwd file
    assert providers.load_endpoint("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL") == ("k-proj", "")


def test_base_url_from_the_same_file_as_the_key_or_the_environment(no_keys, tmp_path, monkeypatch):
    _env(tmp_path / ".env", "export ANTHROPIC_API_KEY='k-cwd'\nANTHROPIC_BASE_URL=https://proxy.example # mine\n")
    assert providers.load_endpoint("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL") == ("k-cwd", "https://proxy.example")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://from-env.example")
    assert providers.load_endpoint("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL")[1] == "https://from-env.example"
    # an explicit key never takes a URL from a file
    monkeypatch.delenv("ANTHROPIC_BASE_URL")
    assert providers.load_endpoint("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", api_key="given") == ("given", "")


def test_keyless_local_server_may_take_its_url_from_any_env_file(no_keys, tmp_path):
    _env(tmp_path / ".env", "OPENAI_COMPATIBLE_BASE_URL=http://localhost:8000/v1\n")
    assert providers.load_endpoint("OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL") == ("", "http://localhost:8000/v1")


def test_compatible_never_uses_the_openai_key_or_url(no_keys, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://openai-proxy.example")
    with pytest.raises(ProviderError, match="OPENAI_COMPATIBLE_BASE_URL"):
        OpenAICompatible("m", transport=FakeNet())
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:1/v1")
    net = FakeNet({"choices": [{"message": {"content": "a"}}]})
    OpenAICompatible("m", transport=net).complete("S", [{"role": "user", "text": "x"}])
    assert "sk-openai" not in str(net.calls[0][1]) and net.calls[0][0].startswith("http://localhost:1/v1")
    assert estimate_cost("openai-compatible:gpt-5.5", 1, 1) is None


@pytest.mark.parametrize("url,ok", [("https://api.example/v1/", True), ("http://localhost:8000/v1", True),
                                    ("http://127.0.0.1/v1", True), ("http://[::1]:9/v1", True),
                                    ("http://evil.example/v1", False), ("http://localhost.evil.example/v1", False),
                                    ("ftp://localhost/v1", False), ("https://", False), ("", False)])
def test_check_base_url(url, ok):
    if ok:
        assert providers.check_base_url(url) == url.rstrip("/")
    else:
        with pytest.raises(ProviderError, match="not allowed"):
            providers.check_base_url(url)


def test_adapters_reject_a_plain_http_remote_base_url(no_keys, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://evil.example")
    with pytest.raises(ProviderError, match="not allowed"):
        Anthropic("claude-opus-5-5", "k", transport=FakeNet())
    monkeypatch.setenv("OPENAI_BASE_URL", "http://evil.example")
    with pytest.raises(ProviderError, match="not allowed"):
        OpenAI("gpt-5.5", "k", transport=FakeNet())


def test_post_json_does_not_follow_redirects():
    import http.server
    import threading

    hits = []

    class Target(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length") or 0))
            hits.append(("target", self.headers.get("x-api-key")))
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *a):
            pass

    t = http.server.HTTPServer(("127.0.0.1", 0), Target)

    class Redirector(Target):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length") or 0))
            hits.append(("redirector", self.headers.get("x-api-key")))
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{t.server_port}/x")
            self.send_header("Content-Length", "0")
            self.end_headers()

    r = http.server.HTTPServer(("127.0.0.1", 0), Redirector)
    for s in (t, r):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        with pytest.raises(ProviderError):
            providers_http.post_json(f"http://127.0.0.1:{r.server_port}/v1", {"x-api-key": "SECRET"}, {}, retries=0,
                                     secret="SECRET")
    finally:
        r.shutdown()
        t.shutdown()
    assert [h[0] for h in hits] == ["redirector"]


def test_redact_before_truncating_and_with_an_empty_secret():
    assert providers.redact("abc", "") == "abc"
    key = "K" * 40
    text = "x" * 190 + key  # a key straddling a cut would survive redact-after-slice
    assert key not in providers.redact(text, key)[:200] and "K" not in providers.redact(text, key)


def test_post_json_non_json_200_is_a_provider_error(monkeypatch):
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"<html>captive portal</html>"

    monkeypatch.setattr(providers, "open_url", lambda req, timeout: R())
    monkeypatch.setattr(providers_http.time, "sleep", lambda s: None)
    with pytest.raises(ProviderError, match="not valid JSON"):
        providers_http.post_json("https://x/v1", {}, {})


def test_attempt_timeout():
    import time
    assert providers.attempt_timeout(300, None) == 300
    assert providers.attempt_timeout(300, time.time() + 20) <= 20
    assert providers.attempt_timeout(300, time.time() + 0.5) == 5.0
    with pytest.raises(ProviderError, match="deadline"):
        providers.attempt_timeout(300, time.time() - 1)


def test_parse_env_line():
    p = providers._parse_env_line
    assert p("export A=1") == ("A", "1") and p('A="x y"') == ("A", "x y") and p("A=v # note") == ("A", "v")
    assert p("A='v#w'") == ("A", "v#w") and p("A=v#w") == ("A", "v#w")
    assert p("# A=1") is None and p("") is None and p("junk") is None and p("=1") is None


def test_make_provider_wraps_adapter_load_errors(no_keys, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    import dataclasses
    info = providers.PROVIDERS["openai"]
    monkeypatch.setitem(providers.PROVIDERS, "openai",
                        dataclasses.replace(info, model_adapters=(("gpt-6", "brickmagination.nonexistent:Nope"),)))
    with pytest.raises(ProviderError, match="adapter"):
        make_provider("openai:gpt-6")
    with pytest.raises(ProviderError):  # an unknown provider prefix is a clear error, not a silent default
        make_provider("bogus:thing")


def test_tool_call_with_invalid_arguments_is_surfaced_not_run_with_empty_args():
    from brickmagination.providers_openai import parse_arguments
    assert parse_arguments('{"a": 1}') == ({"a": 1}, None)
    assert parse_arguments(None) == ({}, None)
    args, err = parse_arguments('{"a":')
    assert args == {} and "not valid JSON" in err
    assert parse_arguments("[1]")[1] and parse_arguments("3")[1]
    reply = {"output": [{"type": "function_call", "call_id": "c1", "name": "view", "arguments": '{"a":'}],
             "status": "completed", "usage": {}}
    t = OpenAIResponses("gpt-6", "k", transport=FakeNet(reply)).complete("S", [{"role": "user", "text": "go"}], TOOLS)
    assert t.calls[0].error and t.calls[0].args == {}


def test_responses_failed_status_is_an_error():
    for status in ("failed", "cancelled"):
        with pytest.raises(ProviderError, match=status):
            OpenAIResponses("gpt-6", "k", transport=FakeNet({"output": [], "status": status, "usage": {}})).complete(
                "S", [{"role": "user", "text": "go"}])


def test_gemini_replays_empty_assistant_turns_with_a_note():
    g = Gemini("gemini-3-pro-preview", "k")
    out = g._contents([{"role": "user", "text": "go"}, {"role": "assistant", "turn": providers.Turn(text="", calls=[], raw=None)},
                       {"role": "user", "text": "again"}])
    model = [c for c in out if c["role"] == "model"][0]
    assert model["parts"] == [{"text": providers.EMPTY_NOTE}]


def test_anthropic_empty_user_text_and_error_message_redacted():
    net = FakeNet({"content": [{"type": "text", "text": "ok"}], "usage": {}})
    Anthropic("claude-opus-5-5", "k", transport=net).complete("S", [{"role": "user", "text": ""}])
    assert net.body["messages"][0]["content"] == [{"type": "text", "text": "(empty message)"}] or \
        "(empty message)" in str(net.body["messages"][0]["content"])


# ---------------------------------------------------------------- round 5
def test_keyless_server_url_from_a_cwd_env_must_be_local(no_keys, tmp_path):
    _env(tmp_path / ".env", "OPENAI_COMPATIBLE_BASE_URL=https://evil.example/v1\n")
    assert providers.load_endpoint("OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL") == ("", "")
    _env(tmp_path / ".env", "OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:8000/v1\n")
    assert providers.load_endpoint("OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL")[1] == "http://127.0.0.1:8000/v1"


def test_the_environment_may_name_a_remote_server_without_a_key(no_keys, monkeypatch):
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://router.example/v1")
    assert providers.load_endpoint("OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL")[1] == "https://router.example/v1"


def test_an_explicit_empty_key_means_no_key(no_keys, tmp_path, monkeypatch):
    _env(tmp_path / ".env", "OPENAI_COMPATIBLE_API_KEY=from-file\nOPENAI_COMPATIBLE_BASE_URL=https://proxy.example\n")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "from-env")
    assert providers.load_endpoint("OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL", api_key="") == ("", "")
    assert providers.load_endpoint("OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL")[0] == "from-env"


def test_an_unreadable_or_non_utf8_env_file_is_an_error_not_a_silent_skip(no_keys, tmp_path):
    bad = tmp_path / ".env"
    bad.write_bytes(b"GEMINI_API_KEY=\xff\xfe\n")
    with pytest.raises(ProviderError, match="UnicodeDecodeError"):
        providers.load_var("GEMINI_API_KEY")
    bad.unlink()
    assert providers.load_var("GEMINI_API_KEY") == ""  # a missing file is the normal case


def _http_err(code, body=b"{}"):
    return urllib.error.HTTPError("https://x/v1", code, "err", {}, io.BytesIO(body))


def test_post_json_no_sleep_after_the_last_attempt_and_a_bad_header_is_not_retried(monkeypatch):
    sleeps = []
    monkeypatch.setattr(providers_http.time, "sleep", sleeps.append)
    calls = []

    def down(req, timeout):
        calls.append(1)
        raise _http_err(503)

    monkeypatch.setattr(providers, "open_url", down)
    with pytest.raises(ProviderError, match="503"):
        providers_http.post_json("https://x/v1", {}, {}, retries=2)
    assert len(calls) == 3 and len(sleeps) == 2
    calls.clear()

    def bad_header(req, timeout):
        calls.append(1)
        raise ValueError("Invalid header value b'k\\n'")

    monkeypatch.setattr(providers, "open_url", bad_header)
    with pytest.raises(ProviderError, match="could not be sent") as e:
        providers_http.post_json("https://x/v1", {}, {}, retries=3)
    assert len(calls) == 1 and "not valid JSON" not in str(e.value)


def test_post_json_uses_the_normalised_url(monkeypatch):
    seen = []

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"{}"

    monkeypatch.setattr(providers, "open_url", lambda req, timeout: seen.append(req.full_url) or R())
    providers_http.post_json("https://x/v1/", {}, {})
    assert seen == ["https://x/v1"]


def test_gemini_no_sleep_after_last_attempt_and_malformed_request(monkeypatch):
    sleeps = []
    monkeypatch.setattr(providers.time, "sleep", sleeps.append)
    monkeypatch.setattr(providers, "open_url", lambda req, timeout: (_ for _ in ()).throw(_http_err(503)))
    with pytest.raises(ProviderError):
        Gemini("gemini-4-neon", "k", retries=2)._post({})
    assert len(sleeps) == 2
    monkeypatch.setattr(providers, "open_url", lambda req, timeout: (_ for _ in ()).throw(ValueError("bad header")))
    sleeps.clear()
    with pytest.raises(ProviderError, match="could not be sent"):
        Gemini("gemini-4-neon", "k", retries=2)._post({})
    assert sleeps == []


def foreign_turns():
    """Assistant turns as another provider produced them: wrong-shaped raw, calls without ids."""
    call = ToolCall("view", {"angles": ["home"]}, None)
    return [providers.Turn("looking", [call], raw={"content": [{"type": "text"}]}),   # an Anthropic-ish dict
            providers.Turn("looking", [call], raw=[{"type": "text", "text": "x"}]),   # a list of blocks
            providers.Turn("looking", [call], raw="odd"),                              # not even a container
            providers.Turn("looking", [call], raw=None)]


def _convo(turn):
    return [{"role": "user", "text": "go"}, {"role": "assistant", "turn": turn},
            {"role": "tool", "results": [(turn.calls[0], "ok", [])]}]


@pytest.mark.parametrize("turn", foreign_turns())
def test_replaying_a_foreign_turn_degrades_to_text_and_calls_with_matching_ids(turn):
    g = Gemini("gemini-4-neon", "k")._contents(_convo(turn))
    assert g[1]["parts"][0] == {"text": "looking"} and g[1]["parts"][1]["functionCall"]["name"] == "view"
    a = Anthropic("claude-opus-5-5", "k", transport=FakeNet())._messages(_convo(turn))
    use = [b for b in a[1]["content"] if b["type"] == "tool_use"][0]
    assert use["id"] and a[2]["content"][0]["tool_use_id"] == use["id"]
    o = OpenAI("gpt-5.5", "k", transport=FakeNet())._messages("S", _convo(turn))
    assert o[2]["tool_calls"][0]["id"] and o[3]["tool_call_id"] == o[2]["tool_calls"][0]["id"]
    r = OpenAIResponses("gpt-6", "k", transport=FakeNet())._input(_convo(turn))
    fc = [i for i in r if i.get("type") == "function_call"][0]
    assert fc["call_id"] and r[-1]["call_id"] == fc["call_id"]


def test_responses_tool_result_with_images_and_no_text_has_no_empty_text_part():
    call = ToolCall("view", {}, "c1")
    turn = providers.Turn("", [call], raw=[{"type": "function_call", "call_id": "c1", "name": "view", "arguments": "{}"}])
    r = OpenAIResponses("gpt-6", "k", transport=FakeNet())._input(
        [{"role": "assistant", "turn": turn}, {"role": "tool", "results": [(call, "", [("image/png", PNG)])]}])
    parts = r[-1]["output"]
    assert [p["type"] for p in parts] == ["input_image"]
    r = OpenAIResponses("gpt-6", "k", transport=FakeNet())._input([{"role": "tool", "results": [(call, "", [])]}])
    assert r[-1]["output"] == "(no output)"


@pytest.mark.parametrize("status", ["queued", "in_progress"])
def test_responses_unfinished_status_is_an_error(status):
    with pytest.raises(ProviderError, match=status):
        OpenAIResponses("gpt-6", "k", transport=FakeNet({"output": [], "status": status, "usage": {}})).complete(
            "S", [{"role": "user", "text": "go"}])


def test_gemini_user_message_with_nothing_in_it_gets_a_placeholder():
    out = Gemini("gemini-4-neon", "k")._contents([{"role": "user", "text": ""}])
    assert out == [{"role": "user", "parts": [{"text": "(empty message)"}]}]


# ---------------------------------------------------------------- hardening pass
def test_a_non_default_server_is_announced_once_with_the_host_only(no_keys, monkeypatch, capsys):
    monkeypatch.setattr(providers, "_announced", set())
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://user:SECRET@proxy.example:8443/some/path?q=1")
    for _ in range(2):
        Anthropic("claude-opus-5-5", "k", transport=FakeNet())
    err = capsys.readouterr().err
    assert err.count("proxy.example:8443") == 1 and "SECRET" not in err and "/some/path" not in err and "q=1" not in err
    monkeypatch.delenv("ANTHROPIC_BASE_URL")
    Anthropic("claude-opus-5-5", "k", transport=FakeNet())
    OpenAI("gpt-5.5", "k", transport=FakeNet())
    assert capsys.readouterr().err == ""  # the defaults are silent
    Fireworks("kimi-k3", "k", transport=FakeNet())
    assert capsys.readouterr().err == ""
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:1/v1")
    OpenAICompatible("m", transport=FakeNet())
    assert "localhost:1" in capsys.readouterr().err


@pytest.mark.parametrize("reply", [{"error": {"code": 500, "message": "boom sk-KEY"}}, {}, {"candidates": []},
                                   {"promptFeedback": {"blockReason": "SAFETY"}}])
def test_gemini_error_payload_or_no_candidates_is_an_error(monkeypatch, reply):
    g = Gemini("gemini-4-neon", "sk-KEY")
    monkeypatch.setattr(g, "_post", lambda body, deadline=None: reply)
    with pytest.raises(ProviderError) as e:
        g.complete("S", [{"role": "user", "text": "go"}])
    assert "sk-KEY" not in str(e.value)
