"""
Resolve which language model provider backs MU/TH/UR.

Order of precedence for each setting:
    command-line flag -> MUTHUR_* environment variable -> config (plugin over global)
    -> provider default.
"""
import os
from dataclasses import dataclass, field

from muthur_gpt import constants

DEFAULT_PROVIDER = "ollama"
PROVIDERS = ("openai", "anthropic", "ollama", "github", "apple", "openai_compatible")

DEFAULT_MODELS = {
    "openai": "gpt-4.1-mini",
    "anthropic": "claude-opus-5-5",
    "ollama": "llama3.2:3b",
    "github": "openai/gpt-4.1-mini",
    "apple": "system",
    "openai_compatible": "local-model",
}

DEFAULT_BASE_URLS = {
    "openai": None,  # SDK default
    "anthropic": None,  # SDK default
    "ollama": "http://localhost:11434",
    "github": "https://models.github.ai/inference",
    "apple": None,  # on-device
    "openai_compatible": "http://localhost:1234/v1",
}


class SettingsError(Exception):
    """Raised when provider settings are invalid or incomplete."""


@dataclass
class ProviderSettings:
    provider: str
    model: str
    base_url: str = None
    api_key: str = None
    # Provider-specific extras from config["providers"][provider]
    options: dict = field(default_factory=dict)
    debug_errors: bool = False


def _cli(args, name):
    return getattr(args, name, None) if args is not None else None


def _normalise_ollama_host(host):
    """OLLAMA_HOST may be 'host:port' without a scheme."""
    if host and "://" not in host:
        host = "http://" + host
    return host.rstrip("/") if host else host


def resolve(args, config, env=None):
    """
    Build ProviderSettings from CLI args, environment and config.
    `config` only needs a .get(key, default) method.
    """
    env = os.environ if env is None else env

    provider = (
        _cli(args, "provider")
        or env.get(constants.ENVVAR_PROVIDER)
        or config.get(constants.CONFIG_KEY_PROVIDER)
        or DEFAULT_PROVIDER
    ).strip().lower().replace("-", "_")
    if provider == "claude":
        provider = "anthropic"
    if provider in ("copilot", "github_models"):
        provider = "github"
    if provider not in PROVIDERS:
        raise SettingsError(
            f"Unknown provider '{provider}'. Supported: {', '.join(PROVIDERS)}")

    provider_options = dict(
        (config.get(constants.CONFIG_KEY_PROVIDERS) or {}).get(provider) or {})

    # Legacy key kept for existing OpenAI configs
    legacy_model = config.get(constants.CONFIG_KEY_OPENAI_MODEL) if provider == "openai" else None
    model = (
        _cli(args, "model")
        or env.get(constants.ENVVAR_MODEL)
        or provider_options.pop("model", None)
        or config.get(constants.CONFIG_KEY_MODEL)
        or legacy_model
        or DEFAULT_MODELS[provider]
    )

    base_url = (
        _cli(args, "base_url")
        or env.get(constants.ENVVAR_BASE_URL)
        or provider_options.pop("base_url", None)
        or config.get(constants.CONFIG_KEY_BASE_URL)
    )
    if not base_url and provider == "ollama":
        base_url = env.get(constants.ENVVAR_OLLAMA_HOST)
    if not base_url:
        base_url = DEFAULT_BASE_URLS[provider]
    if provider == "ollama":
        base_url = _normalise_ollama_host(base_url)
        # Accept an OpenAI-style URL by mistake: native API lives at the root
        if base_url.endswith("/v1"):
            base_url = base_url[:-3]

    api_key = _cli(args, "api_key")
    if provider == "openai":
        api_key = api_key or env.get(constants.ENVVAR_OPENAI_API_KEY) or \
            config.get(constants.CONFIG_KEY_OPENAI_API_KEY)
    elif provider == "github":
        api_key = api_key or next(
            (env[v] for v in constants.ENVVARS_GITHUB_TOKEN if env.get(v)), None) \
            or _gh_cli_token()
    elif provider == "openai_compatible":
        api_key = api_key or provider_options.pop("api_key", None) or "not-needed"
    # anthropic: the SDK resolves ANTHROPIC_API_KEY or an `ant auth login` profile itself

    debug_errors = bool(
        _cli(args, "debug_errors") or config.get(constants.CONFIG_KEY_DEBUG_ERRORS))

    settings = ProviderSettings(
        provider=provider, model=model, base_url=base_url, api_key=api_key,
        options=provider_options, debug_errors=debug_errors)
    _check_credentials(settings)
    return settings


def _gh_cli_token():
    """Use the GitHub CLI login if no token variable is set."""
    import shutil
    import subprocess
    if not shutil.which("gh"):
        return None
    try:
        out = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    token = out.stdout.strip()
    return token or None


def _check_credentials(settings):
    if settings.provider == "openai" and not settings.api_key:
        raise SettingsError(
            "No OpenAI API key found. Set OPENAI_API_KEY, pass --api-key, "
            "or choose another provider with --provider.")
    if settings.provider == "github" and not settings.api_key:
        raise SettingsError(
            "No GitHub token found. Set COPILOT_GITHUB_TOKEN, GH_TOKEN or GITHUB_TOKEN (fine-grained token with "
            "'models: read') or run 'gh auth login'.")
