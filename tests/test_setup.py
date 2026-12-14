"""API key handling and `brickmagination doctor`: no network, never prints a key."""

import io
import urllib.error

import pytest

from brickmagination import cli, doctor, providers
from brickmagination.providers import ApiKeyError, Gemini, load_key

SECRET = "AIza-test-SECRET-value-123"


@pytest.fixture
def no_key(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(providers, "ENV_FILE", tmp_path / "project" / ".env")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_missing_key_message_names_variable_file_and_url(no_key):
    with pytest.raises(ApiKeyError) as e:
        load_key()
    msg = str(e.value)
    assert "GEMINI_API_KEY" in msg and ".env" in msg and "https://aistudio.google.com/apikey" in msg


def test_empty_placeholder_counts_as_missing(no_key):
    (no_key / ".env").write_text("GEMINI_API_KEY=\n")
    with pytest.raises(ApiKeyError):
        load_key()


def test_key_from_cwd_env_file_and_environment(no_key, monkeypatch):
    (no_key / ".env").write_text(f"# comment\nGEMINI_API_KEY='{SECRET}'\n")
    assert load_key() == SECRET
    assert providers.key_source() == str(no_key / ".env")
    monkeypatch.setenv("GEMINI_API_KEY", "from-env")
    assert load_key() == "from-env" and providers.key_source() == "environment"


def test_cli_exits_with_short_message_when_key_missing(no_key, capsys):
    rc = cli.main(["build", "--prompt", "a small duck", "--out", str(no_key / "runs")])
    err = capsys.readouterr().err
    assert rc == 2 and "GEMINI_API_KEY" in err and ".env" in err and "aistudio.google.com/apikey" in err
    assert "Traceback" not in err


def test_rejected_key_gives_the_same_kind_of_message_and_never_prints_the_key(monkeypatch, capsys):
    body = b'{"error": {"code": 400, "message": "API key not valid. Please pass a valid API key."}}'

    def refuse(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(body))

    monkeypatch.setattr(providers, "open_url", refuse)
    g = Gemini("gemini-4-neon", api_key=SECRET, retries=0)
    with pytest.raises(ApiKeyError) as e:
        g.complete("sys", [{"role": "user", "text": "hi"}])
    assert "GEMINI_API_KEY" in str(e.value) and SECRET not in str(e.value) and "aistudio.google.com/apikey" in str(e.value)


def test_rate_limit_is_not_reported_as_a_bad_key(monkeypatch):
    body = b'{"error": {"code": 429, "message": "Quota exceeded ... limit: 0"}}'

    def limited(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {}, io.BytesIO(body))

    monkeypatch.setattr(providers, "open_url", limited)
    with pytest.raises(providers.ProviderError) as e:
        Gemini("gemini-4-neon", api_key=SECRET, retries=0).complete("sys", [{"role": "user", "text": "hi"}])
    assert not isinstance(e.value, ApiKeyError) and "paid" in str(e.value) and SECRET not in str(e.value)


def test_doctor_reports_yes_no_only_and_gives_fixes(monkeypatch, tmp_path):
    monkeypatch.setattr(providers, "ENV_FILE", tmp_path / "project" / ".env")  # never read the real .env
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", SECRET)
    monkeypatch.setenv("OPENAI_API_KEY", SECRET + "-openai")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(doctor.lpub, "lpub3d_bin", lambda: "/nowhere/LPub3D")
    monkeypatch.setattr(doctor, "check_meshes", lambda: doctor.Check("BrickNet meshes", False, "none found", "fetch-meshes fix"))
    monkeypatch.setattr(doctor, "CHECKS", (doctor.check_python, doctor.check_meshes, doctor.check_lpub3d, doctor.check_key))
    out = io.StringIO()
    rc = doctor.run_doctor(out)
    text = out.getvalue()
    assert rc == 1 and SECRET not in text
    assert "[ok] API keys: GEMINI_API_KEY: yes" in text and "ANTHROPIC_API_KEY: no" in text and "OPENAI_API_KEY: yes" in text
    assert "[FAIL] LPub3D" in text and "LPUB3D_BIN" in text
    assert "fetch-meshes fix" in text and "No API call was made" in text


def test_doctor_key_missing_says_no_and_how_to_fix(no_key, monkeypatch):
    for v in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_COMPATIBLE_BASE_URL", "OPENAI_COMPATIBLE_API_KEY", "FIREWORKS_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    c = doctor.check_key()
    assert not c.ok and "GEMINI_API_KEY: no" in c.detail and ".env.example" in c.fix and "aistudio.google.com/apikey" in c.fix


def test_doctor_lists_the_compatible_endpoint_variables(no_key, monkeypatch):
    for v in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_COMPATIBLE_BASE_URL", "OPENAI_COMPATIBLE_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:8000/v1")
    c = doctor.check_key()
    assert "OPENAI_COMPATIBLE_BASE_URL: yes (environment)" in c.detail and "http://localhost" not in c.detail
    assert "OPENAI_COMPATIBLE_BASE_URL" in c.fix


def test_doctor_survives_an_unreadable_env_file(no_key, monkeypatch, tmp_path):
    (tmp_path / ".env").write_bytes(b"GEMINI_API_KEY=\xff\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert "GEMINI_API_KEY: no" in doctor.check_key().detail


def test_cli_shows_a_short_message_when_the_script_check_cannot_start(monkeypatch, capsys, tmp_path):
    from brickmagination import guard

    def boom(*a, **k):
        raise guard.GuardUnavailable("the script check could not start")

    monkeypatch.setattr(cli, "_main", boom)
    assert cli.main(["build", "x"]) == 2
    assert "could not start" in capsys.readouterr().err


def test_doctor_checks_the_script_check_tables(monkeypatch):
    from brickmagination import guard

    assert doctor.check_script_check().ok
    monkeypatch.setattr(guard, "_cache", None)
    monkeypatch.setattr(guard, "_build_tables", lambda: guard._UNAVAILABLE)
    monkeypatch.setattr(guard, "_last_failure", "exit code 1: boom")
    c = doctor.check_script_check()
    assert not c.ok and "boom" in c.detail
