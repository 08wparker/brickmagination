"""scripts/compare_providers.py: skip logic, dry run and failure isolation. No network, no keys."""

import importlib.util
from pathlib import Path

import pytest

from brickmagination import providers

spec = importlib.util.spec_from_file_location("compare_providers", Path(__file__).resolve().parents[1] / "scripts" / "compare_providers.py")
cp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cp)


@pytest.fixture
def env(monkeypatch, tmp_path):
    for v in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_COMPATIBLE_API_KEY",
              "OPENAI_COMPATIBLE_BASE_URL", "FIREWORKS_API_KEY", "OPENAI_MODEL"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(providers, "ENV_FILE", tmp_path / "p" / ".env")
    monkeypatch.chdir(tmp_path)
    return monkeypatch


def test_skip_names_the_variable_not_the_value(env):
    env.setenv("GEMINI_API_KEY", "SECRET-VALUE")
    got = dict(cp.plan(cp.default_models()))
    assert list(got) == ["gemini:gemini-4-neon", "anthropic:claude-opus-5-5", cp.OPENAI_PLACEHOLDER, "fireworks:kimi-k3"]
    assert "FIREWORKS_API_KEY" in got["fireworks:kimi-k3"]
    assert got["gemini:gemini-4-neon"] is None
    assert "ANTHROPIC_API_KEY" in got["anthropic:claude-opus-5-5"]
    assert "OPENAI_MODEL" in got[cp.OPENAI_PLACEHOLDER]
    assert "SECRET-VALUE" not in "".join(v or "" for v in got.values())


def test_openai_model_env_replaces_placeholder(env):
    env.setenv("OPENAI_MODEL", "some-model")
    env.setenv("OPENAI_API_KEY", "k")
    assert dict(cp.plan(cp.default_models()))["openai:some-model"] is None


def test_dry_run_spends_nothing(env, capsys):
    env.setenv("GEMINI_API_KEY", "k")
    env.setattr(cp, "run_build", lambda *a, **k: pytest.fail("must not build"))
    assert cp.main(["a duck", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "would run gemini:gemini-4-neon" in out and "SKIP      anthropic:claude-opus-5-5" in out and "ANTHROPIC_API_KEY" in out
    assert not Path("runs").exists()


def test_failure_does_not_stop_the_others_and_results_are_written(env, tmp_path):
    env.setenv("GEMINI_API_KEY", "k")

    def fake_build(prompt, model, run_dir=None, **kw):
        if model.endswith("neon"):
            raise RuntimeError("boom")
        run_dir.mkdir(parents=True)
        return {"model": model, "run_dir": str(run_dir), "valid": True, "parts": 90, "turns": 5, "seconds": 12.0,
                "stop_reason": "finished", "est_cost_usd": 0.5, "est_cost_capped_basis_usd": 0.6,
                "input_tokens": 1, "output_tokens": 1}

    env.setattr(cp, "run_build", fake_build)
    env.setattr(cp, "add_instructions", lambda r, out: r)
    env.setattr(cp, "review_scores", lambda d: {"overall": 0.7, "tidiness": 0.9})
    assert cp.main(["a duck", "--models", "gemini:gemini-4-neon,gemini:gemini-4-hydrogen", "--out", str(tmp_path / "runs")]) == 0
    folder = next((tmp_path / "runs").iterdir())
    md = (folder / "results.md").read_text()
    assert "boom" in md and "| gemini:gemini-4-hydrogen | none sent (provider default) | yes | 90 | 5 | $0.50 | 12.0 | 0.70 | 0.90 | finished" in md
    assert (folder / "contact_sheet.png").exists()


def test_compatible_needs_its_own_base_url_not_the_openai_one(env):
    env.setenv("OPENAI_BASE_URL", "https://openai-proxy.example")
    env.setenv("OPENAI_API_KEY", "SECRET-VALUE")
    reason = cp.skip_reason("openai-compatible:local-model")
    assert "OPENAI_COMPATIBLE_BASE_URL" in reason and "SECRET-VALUE" not in reason
    env.setenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:8000/v1")
    assert cp.skip_reason("openai-compatible:local-model") is None
