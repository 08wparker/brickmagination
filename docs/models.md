# Choosing a model

```
brickmagination run "a red barn" --model gemini:gemini-4-neon        # the default
brickmagination run "a red barn" --model anthropic:claude-opus-5-5
brickmagination run "a red barn" --model openai:<model id>
brickmagination run "a red barn" --model openai-compatible:<model id>   # needs OPENAI_COMPATIBLE_BASE_URL
```

`--model provider:model` is exact. A bare name is routed by prefix: `gemini-*` to Gemini, `claude-*` to Anthropic,
`gpt-*` and `o<digit>*` to OpenAI. Anything else needs the prefix; a model id that contains a colon (an Ollama tag such as
`llama3:8b`) is written `openai-compatible:llama3:8b`. `compare --models a,b` takes the same names.

| provider | key variable | base URL variable | cost estimate |
|---|---|---|---|
| `gemini` | `GEMINI_API_KEY` | none | built in; input counted at 1.25x for the run caps |
| `anthropic` | `ANTHROPIC_API_KEY` | `ANTHROPIC_BASE_URL` (optional) | built in for claude-fable-5-2, claude-opus-5-5, claude-sonnet-5-5 |
| `openai` | `OPENAI_API_KEY` | `OPENAI_BASE_URL` (optional) | none |
| `openai-compatible` | `OPENAI_COMPATIBLE_API_KEY` (optional) | `OPENAI_COMPATIBLE_BASE_URL` (required) | none (unknown, so `--max-total-tokens` applies) |
| `fireworks` | `FIREWORKS_API_KEY` | none (fixed: `https://api.fireworks.ai/inference/v1`) | built in for kimi-k3, qwen3p8-max, deepseek-v4p1-flash, glm-5p3-flash |

Set a key in your shell or in a `.env` file in the folder you run brickmagination from. A missing key stops the run with a message
that names the right variable. For a local server or a router, point `OPENAI_COMPATIBLE_BASE_URL` at its `/v1` address (for example
`http://localhost:8000/v1`); brickmagination posts to `<base>/chat/completions` with `max_tokens`, and sends no
`Authorization` header if `OPENAI_COMPATIBLE_API_KEY` is unset. Your `OPENAI_API_KEY` is never sent to such a server, and even
bare `gpt-*` names routed there are priced as unknown.

**Base-URL rule.** A `*_BASE_URL` is honoured only from the process environment, or from the same `.env` file the key was read
from; a base URL in some other `.env` (for example one in the folder you happen to run from) is ignored, so a stray file cannot
redirect your key. With no key configured (a keyless local server) a `.env` may name only a server on this machine; a remote
server must come from the environment. The URL must be `https://`, or `http://` to `localhost`, `127.0.0.1` or `[::1]`. Redirects are never followed.

## Cost caps

A model with a known price is capped by `--max-cost` (USD). A model with no known price (everything on `openai`,
`openai-compatible`, and `claude-haiku-5-5`) is capped by `--max-total-tokens` instead, and `run-modules` refuses it because
it needs a cost cap. Prices are only listed when they could be checked against the provider's own pricing page; add a model to
`PRICES` in `src/brickmagination/providers.py` to get cost caps for it.

`--max-call-tokens` defaults to 32768 (16384 for OpenAI and compatible servers, whose limits were not verified) and is clamped
to the model's own limit where known: 65536 for Gemini 4, 128000 for Claude 5.

## What has actually been run

- **Run end to end (real builds):** `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`.
- **Unit-tested only, never called live:** the Anthropic adapter and the OpenAI / OpenAI-compatible adapters. Their tests
  (`tests/test_providers.py`) use a fake HTTP layer and check request bodies and response parsing against the providers' documentation
  as read on 2026-12-12. Expect to fix small things on the first real call, and please report them.

Known gaps in the untested adapters: Claude thinking is left at the model default (no `thinking` or `effort` parameter is
sent); large `--max-call-tokens` values on Anthropic use a non-streaming request, and whether the API accepts that at very large
sizes was not verified; OpenAI images from the `view` tool are sent in a user message after the tool message, because
Chat Completions tool messages carry text.

## Adding an adapter

1. Write `src/brickmagination/providers_<name>.py` with a class whose constructor is `(model, api_key=None, *, ...)` and which has
   `model` and one method. Raise `ApiKeyError` (from `providers.py`) when the key is missing, using `missing_key_message`.

   ```python
   def complete(self, system: str, messages: list[dict], tools: list[dict] | None = None, *,
                max_output_tokens: int = 16384, json_output: bool = False, deadline: float | None = None) -> Turn: ...
   ```

   Neutral messages: `{"role": "user", "text", "images": [(mime, bytes)]}`; `{"role": "assistant", "turn": Turn}` (send
   back `turn.raw`, which you set to whatever you need to replay the reply, such as signed thinking blocks);
   `{"role": "tool", "results": [(ToolCall, text, [(mime, bytes)])]}`. Tools are `{"name", "description", "parameters"}` with a JSON
   schema. Return `Turn(text, calls, input_tokens, output_tokens, stop_reason, raw)`; `output_tokens` must include thinking.
   Map the provider's stop reason so a reply cut off by the output limit is `"MAX_TOKENS"` (the loop then tells the model to
   think less); use `"STOP"` for a normal end.
2. Add one `ProviderInfo` to `PROVIDERS` in `providers.py`: adapter `"module:Class"`, key variable, key URL, optional base URL
   variable, the cost-cap input multiplier, the default and maximum output tokens per call.
3. Add prices to `PRICES` only if you verified them. `providers_http.post_json` does the retries and key redaction; take a
   `transport=` argument as the existing adapters do so tests can fake the network.
4. Add a case to `tests/test_providers.py`.

## Reasoning level

`--reasoning low|medium|high` (default `medium`; run, build, compare, and `scripts/compare_providers.py`) is recorded as
`reasoning` in result.json and mapped per provider. Thinking tokens always count in `output_tokens`, so every cap sees them.

| provider | request field | provider default when nothing is sent |
|---|---|---|
| `gemini` | `generationConfig.thinkingConfig.thinkingLevel` | `medium` (documented for gemini-4-argon; not stated for neon, hydrogen, carbon) |
| `anthropic` | `output_config.effort` (adaptive thinking itself is left at the default) | medium on opus-5-5 and haiku-5-5, high on fable-5-2 and sonnet-5-5 |
| `openai` | `reasoning_effort` (Chat Completions) | medium on the GPT-6 models documented |
| `openai-compatible` | nothing is sent (unknown servers may reject it) | the server's own |

## OpenAI models and the Responses API

The Chat Completions adapter cannot drive the build loop on the current GPT-6 models: OpenAI's pages say tool calling
requires the Responses API for GPT-6 Astra, GPT-6.1 Sol, GPT-6.1 Terra, GPT-6.2 Astra, GPT-6.2 Sol and GPT-6.3 Astra, and GPT-6 Luna
supports Chat Completions function calling only with `reasoning_effort` set to `none`. A Responses adapter would use
`POST /v1/responses` with `instructions`, `input` items, flat `{"type": "function", "name", ...}` tools, `max_output_tokens`
and `reasoning.effort`, read `function_call` output items (`call_id`, `arguments`), answer with `function_call_output`
items (whose output may hold `input_image` parts), and send the reasoning items back with the tool outputs.
Verified prices are in `PRICES` (standard rate, prompts up to 272K tokens). It is not built yet.

## Fireworks (open-weight models)

`--model fireworks:kimi-k3` (a bare name means `accounts/fireworks/models/<name>`; a full path also works) uses Fireworks'
OpenAI-compatible Chat Completions endpoint. Not run live yet. From Fireworks' docs (2026-12-12), standard serverless rates per
1M tokens (input / output): kimi-k3 $3 / $15 (text and images, function calling shown in the quickstart; the best candidate),
qwen3p8-max $2 / $6 (text and images; tool calling not confirmed), deepseek-v4p1-flash $0.30 / $1.20 and glm-5p3-flash
$0.15 / $0.50 (both text and images, tool calling not confirmed). The strongest GLM, glm-5p3, and minimax-m3 are text only.
Fireworks documents `max_tokens` as allowed up to the model's context window (lowered to fit rather than rejected), so the default per call is 65536: an earlier 100-piece character run of qwen3p8-max failed only because an earlier 16384 default let its thinking use the whole call. A text-only model would need the `view` tool to
return the review text (measures and findings) instead of images; that mode does not exist yet.

## One prompt on seven models

Prompt: "a red fire engine with a grey extending ladder, black wheels and a white stripe, about 100 pieces". All seven builds were valid.
This is **one run per model**, so it is an illustration, not a ranking. Another run can differ a lot. Costs are list-price estimates
from token counts (Gemini input without the 1.25x). kimi-k3p1-pro has no list price in our table, so no cost is shown; its run was limited by a token cap instead. Pictures: [examples/fire-engine-providers](../examples/fire-engine-providers/).

| model | pieces | turns | est. cost | build time | booklet pages |
|---|---|---|---|---|---|
| claude-opus-5-5 | 83 | 4 | $0.38 | 2.1 min | 16 |
| kimi-k3 | 90 | 7 | $1.08 | 15.6 min | 16 |
| kimi-k3p1-pro | 104 | 21 | no list price | 12.5 min | 18 |
| qwen3p8-max | 94 | 13 | $1.26 | 17.1 min | 16 |
| gemini-4-neon | 108 | 5 | $0.74 | 6.8 min | 23 |
| gpt-6.1-sol | 100 | 11 | $0.29 | 3.6 min | 19 |
| gpt-6.2-astra | 100 | 8 | $0.62 | 2.1 min | 24 |

Note: gpt-6.3-astra was run once on a different 100-piece character figure (not published) with the same settings: valid, 100 parts, 13 turns, about $1.43 at list price (148,701 input / 5,931 output tokens, cache discounts not counted), 3.0 min build; not directly comparable with the rows above.
