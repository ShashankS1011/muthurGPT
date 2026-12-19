import pytest

from muthur_gpt import llm_settings
from tests.conftest import FakeConfig, make_args


def resolve(args=None, config=None, env=None):
    return llm_settings.resolve(args or make_args(), config or FakeConfig(), env=env or {})


def test_default_is_ollama():
    s = resolve()
    assert (s.provider, s.model, s.base_url) == ("ollama", "llama3.2:3b", "http://localhost:11434")


def test_openai_needs_key():
    with pytest.raises(llm_settings.SettingsError, match="OPENAI_API_KEY"):
        resolve(make_args(provider="openai"))
    s = resolve(make_args(provider="openai"), env={"OPENAI_API_KEY": "sk-test"})
    assert (s.provider, s.model, s.api_key) == ("openai", "gpt-4.1-mini", "sk-test")


def test_cli_beats_env_beats_config():
    config = FakeConfig(provider="openai")
    env = {"MUTHUR_PROVIDER": "anthropic"}
    assert resolve(config=config, env=env).provider == "anthropic"
    assert resolve(make_args(provider="ollama"), config, env).provider == "ollama"


@pytest.mark.parametrize("alias,expected", [
    ("claude", "anthropic"), ("copilot", "github"), ("openai-compatible", "openai_compatible")])
def test_aliases(alias, expected):
    s = resolve(make_args(provider=alias, api_key="x"))
    assert s.provider == expected


def test_unknown_provider_lists_supported():
    with pytest.raises(llm_settings.SettingsError, match="Supported: openai, anthropic"):
        resolve(make_args(provider="skynet"))


def test_legacy_openai_model_still_used():
    config = FakeConfig(provider="openai", openai_model="gpt-4o")
    assert resolve(config=config, env={"OPENAI_API_KEY": "k"}).model == "gpt-4o"


def test_per_provider_config_section():
    config = FakeConfig(providers={"ollama": {"model": "qwen3:1.7b", "num_ctx": 16384}})
    s = resolve(make_args(provider="ollama"), config)
    assert s.model == "qwen3:1.7b"
    assert s.options == {"num_ctx": 16384}
    assert s.base_url == "http://localhost:11434"


def test_ollama_host_env_and_v1_suffix():
    s = resolve(make_args(provider="ollama"), env={"OLLAMA_HOST": "pi.local:11434"})
    assert s.base_url == "http://pi.local:11434"
    s = resolve(make_args(provider="ollama", base_url="http://mac.local:11434/v1"))
    assert s.base_url == "http://mac.local:11434"


def test_github_token_from_env(monkeypatch):
    s = resolve(make_args(provider="github"), env={"GITHUB_TOKEN": "ghp_x"})
    assert s.api_key == "ghp_x"
    assert s.base_url == "https://models.github.ai/inference"


def test_github_missing_token(monkeypatch):
    monkeypatch.setattr(llm_settings, "_gh_cli_token", lambda: None)
    with pytest.raises(llm_settings.SettingsError, match="gh auth login"):
        resolve(make_args(provider="github"))


def test_local_providers_need_no_key():
    for provider in ("ollama", "apple", "openai_compatible", "anthropic"):
        resolve(make_args(provider=provider))


@pytest.mark.parametrize("env,expected", [
    ({"GH_TOKEN": "gh"}, "gh"),
    ({"GITHUB_TOKEN": "gt", "GH_TOKEN": "gh"}, "gh"),
    ({"COPILOT_GITHUB_TOKEN": "cp", "GH_TOKEN": "gh", "GITHUB_TOKEN": "gt"}, "cp"),
    ({"COPILOT_GITHUB_TOKEN": "", "GITHUB_TOKEN": "gt"}, "gt"),
])
def test_github_token_variables_in_order(monkeypatch, env, expected):
    monkeypatch.setattr(llm_settings, "_gh_cli_token", lambda: "from-gh-cli")
    assert resolve(make_args(provider="github"), env=env).api_key == expected


def test_github_falls_back_to_gh_cli(monkeypatch):
    monkeypatch.setattr(llm_settings, "_gh_cli_token", lambda: "from-gh-cli")
    assert resolve(make_args(provider="copilot"), env={}).api_key == "from-gh-cli"
