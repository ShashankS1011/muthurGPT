"""
Start-up choices: which scenario (plugin) to load and which LLM provider to use.

In an interactive terminal muthur offers numbered menus instead of failing:
- no --plugin, or an unknown one: pick a scenario, or free chat
- no --provider / MUTHUR_PROVIDER: check each provider and pick one that answers

Non-interactive runs (piped input, containers, --no-menu) keep the old
behaviour: default plugin cronus, provider from config, clean errors.
"""
import os
import sys
import types
from concurrent.futures import ThreadPoolExecutor

from muthur_gpt import constants
from muthur_gpt import llm_settings
from muthur_gpt import plugin_base

DEFAULT_PLUGIN = "cronus"
DEFAULT_PROVIDER = llm_settings.DEFAULT_PROVIDER
FREE_CHAT = "free_chat"
HIDDEN_PLUGINS = {"template"}
PROBE_TIMEOUT = 5.0


class MenuCancelled(SystemExit):
    """The user quit a start-up menu."""


def is_interactive():
    return sys.stdin.isatty() and sys.stdout.isatty()


# ---- menus ---------------------------------------------------------------

def select(title, options, default=0, input_fn=input, out=None):
    """
    Show a numbered menu and return the chosen option's key.
    `options` is a list of (key, label). Accepts a number or a key;
    Enter picks the default; q quits.
    """
    out = out or sys.stdout
    keys = [k for k, _ in options]
    print(f"\n{title}", file=out)
    for i, (key, label) in enumerate(options, 1):
        mark = "*" if i - 1 == default else " "
        print(f" {mark}{i:2}) {label}", file=out)
    prompt = f"SPECIFY OPTION [1-{len(options)}, Enter = {default + 1}, q = quit]: "
    while True:
        try:
            answer = input_fn(prompt).strip()
        except EOFError:
            raise MenuCancelled(1)
        if not answer:
            return keys[default]
        if answer.lower() in ("q", "quit", "exit"):
            raise MenuCancelled(0)
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return keys[int(answer) - 1]
        if answer in keys:
            return answer
        print("INVALID OPTION.", file=out)


# ---- scenarios -------------------------------------------------------------

def _plugin_title(name):
    """The plugin's menu description, else the first line of its docstring."""
    cls = plugin_base.all_plugins[name]
    if getattr(cls, "DESCRIPTION", ""):
        return cls.DESCRIPTION
    doc = (cls.__doc__ or "").strip().splitlines()
    return doc[0].strip().rstrip(".") if doc else ""


def plugin_options():
    """Scenario plugins sorted by name, free chat last."""
    names = sorted(n for n in plugin_base.all_plugins
                   if n not in HIDDEN_PLUGINS and n != FREE_CHAT)
    if FREE_CHAT in plugin_base.all_plugins:
        names.append(FREE_CHAT)
    return [(n, f"{n:20} {_plugin_title(n)}".rstrip()) for n in names]


def resolve_plugin(requested, interactive, input_fn=input, out=None):
    """
    Return the plugin to load. Unknown names give a clean error; in an
    interactive terminal the user picks from a menu instead.
    """
    err = sys.stderr if out is None else out
    if requested and requested in plugin_base.all_plugins:
        return requested
    if requested:
        available = ", ".join(k for k, _ in plugin_options())
        print(f"muthur: unknown plugin '{requested}'. Available: {available}", file=err)
        if not interactive:
            raise SystemExit(2)
    elif not interactive:
        return DEFAULT_PLUGIN
    options = plugin_options()
    keys = [k for k, _ in options]
    default = keys.index(DEFAULT_PLUGIN) if DEFAULT_PLUGIN in keys else 0
    return select("SELECT SCENARIO, OR FREE CHAT", options, default, input_fn, out)


# ---- providers -----------------------------------------------------------

def _short_error(e):
    status = getattr(e, "status_code", None)
    name = type(e).__name__
    if status in (401, 403) or "Authentication" in name or "PermissionDenied" in name:
        return f"credentials rejected ({status or name})"
    if status == 429 or "RateLimit" in name:
        return "rate limited (429), try again later"
    if "Connection" in name or "Timeout" in name or "ConnectError" in name:
        return "not reachable"
    text = str(e).strip().splitlines()[0] if str(e).strip() else name
    return text[:90]


def _probe_openai(s):
    import openai
    kwargs = {"api_key": s.api_key, "timeout": PROBE_TIMEOUT, "max_retries": 0}
    if s.base_url:
        kwargs["base_url"] = s.base_url
    openai.OpenAI(**kwargs).models.list()
    return "ready"


def _probe_anthropic(s):
    import anthropic
    anthropic.Anthropic(timeout=PROBE_TIMEOUT, max_retries=0).models.list(limit=1)
    return "ready"


def _probe_ollama(s):
    import httpx2 as httpx
    r = httpx.get(f"{s.base_url}/api/tags", timeout=PROBE_TIMEOUT)
    r.raise_for_status()
    names = {m.get("name", "") for m in r.json().get("models", [])}
    if s.model in names or f"{s.model}:latest" in names:
        return "ready"
    raise RuntimeError(f"running, but model {s.model} is not pulled (ollama pull {s.model})")


def _probe_apple(s):
    if sys.platform != "darwin":
        raise RuntimeError("macOS only")
    try:
        import apple_fm_sdk as fm
    except ImportError:
        raise RuntimeError("apple-fm-sdk not installed (requirements-apple.txt)")
    ok, reason = fm.SystemLanguageModel().is_available()
    if not ok:
        raise RuntimeError(f"unavailable: {reason}")
    return "ready"


def _probe_github(s):
    # No free check call exists, so send the smallest possible request:
    # one token, counted against the free-tier daily limit.
    import openai
    r = openai.OpenAI(api_key=s.api_key, base_url=s.base_url, timeout=PROBE_TIMEOUT * 2,
                      max_retries=0).chat.completions.create(
        model=s.model, max_tokens=1, messages=[{"role": "user", "content": "ping"}])
    if not getattr(r, "choices", None):
        raise RuntimeError(f"unexpected reply from {s.base_url} (proxy or wrong URL?)")
    return "ready"


def _probe_compatible(s):
    import httpx2 as httpx
    r = httpx.get(f"{s.base_url.rstrip('/')}/models", timeout=2.0,
                  headers={"Authorization": f"Bearer {s.api_key}"})
    r.raise_for_status()
    return "ready"


PROBES = {
    "anthropic": _probe_anthropic,
    "ollama": _probe_ollama,
    "apple": _probe_apple,
    "openai": _probe_openai,
    "github": _probe_github,
    "openai_compatible": _probe_compatible,
}


FIX_HINTS = {
    "ollama": "start Ollama (ollama serve, or: docker compose --profile local up -d ollama), "
              "then: ollama pull {model}",
    "anthropic": "run: ant auth login   (or set ANTHROPIC_API_KEY)",
    "openai": "set OPENAI_API_KEY to an OpenAI key (it starts sk-)",
    "github": "set COPILOT_GITHUB_TOKEN, GH_TOKEN or GITHUB_TOKEN (needs models: read), "
              "or run: gh auth login",
    "apple": "needs macOS 26+ with Apple Intelligence on, and: "
             "pip install -r requirements-apple.txt",
    "openai_compatible": "start the server at {base_url}, or set MUTHUR_BASE_URL",
}


def fix_hint(provider, model="", base_url=""):
    return FIX_HINTS.get(provider, "").format(model=model, base_url=base_url)


def configured_provider(args, config, env=None):
    """The provider muthur will use: --provider, MUTHUR_PROVIDER, config, default."""
    env = os.environ if env is None else env
    p = (getattr(args, "provider", None) or env.get(constants.ENVVAR_PROVIDER)
         or config.get(constants.CONFIG_KEY_PROVIDER) or DEFAULT_PROVIDER)
    p = p.strip().lower().replace("-", "_")
    return {"claude": "anthropic", "copilot": "github", "github_models": "github"}.get(p, p)


def probe_provider(provider, args, config, env=None):
    """Return (ready, model, detail) for one provider. Never raises."""
    ns = types.SimpleNamespace(**vars(args)) if args is not None else types.SimpleNamespace()
    ns.provider = provider
    model = llm_settings.DEFAULT_MODELS.get(provider, "")
    s = None
    try:
        s = llm_settings.resolve(ns, config, env)
        model = s.model
        return True, model, PROBES[provider](s)
    except llm_settings.SettingsError as e:
        return False, model, str(e).split(". ")[0]
    except Exception as e:  # noqa: BLE001 - any failure means "not available"
        detail = _short_error(e)
        if detail == "not reachable" and s is not None and s.base_url:
            detail += f" at {s.base_url}"
        return False, model, detail


def _red(text, out):
    return f"\033[1;31m{text}\033[0m" if hasattr(out, "isatty") and out.isatty() else text


def uplink_banner(provider, model, detail, out):
    lines = [
        f"!! UPLINK NOT AVAILABLE: {provider} {model} - {detail}",
        "!! Every query will answer SIGNAL LOST until this is fixed.",
        f"!! Fix: {fix_hint(provider, model, '')}",
        "!! Or choose another provider with --provider (in a terminal, leave it out "
        "to get the uplink menu), or run --debug for offline test replies.",
    ]
    print(_red("\n".join(lines), out), file=out)


def warn_if_unavailable(args, config, interactive, env=None, input_fn=input,
                        out=None, probe=probe_provider):
    """
    Check the provider muthur is about to use and make a failure obvious.
    In a terminal, ask whether to carry on; otherwise warn and carry on.
    Returns True when the provider answered.
    """
    out = out or sys.stderr
    provider = configured_provider(args, config, env)
    if provider not in PROBES:
        return False  # resolve() reports unknown providers
    ok, model, detail = probe(provider, args, config, env)
    if ok:
        print(f"UPLINK: {provider} {model} - {detail}", file=out)
        return True
    uplink_banner(provider, model, detail, out)
    if interactive:
        try:
            answer = input_fn("CONTINUE ANYWAY? [y/N]: ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in ("y", "yes"):
            raise MenuCancelled(2)
    return False


def probe_all(args, config, env=None, probe=probe_provider):
    providers = list(PROBES)
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        results = list(pool.map(lambda p: probe(p, args, config, env), providers))
    return {p: r for p, r in zip(providers, results)}


def provider_was_chosen(args, env=None):
    env = os.environ if env is None else env
    return bool(getattr(args, "provider", None) or env.get(constants.ENVVAR_PROVIDER))


def choose_provider(args, config, env=None, input_fn=input, out=None, probe=probe_provider):
    """
    Check every provider, then pick one: the only one that answers, or the
    user's choice when several do. Exits cleanly when none do.
    """
    out = out or sys.stdout
    configured = configured_provider(None, config, {})
    print("CHECKING UPLINKS...", file=out)
    results = probe_all(args, config, env, probe)
    ready = [(p, m, d) for p, (ok, m, d) in results.items() if ok]
    down = [(p, m, d) for p, (ok, m, d) in results.items() if not ok]

    if not ready:
        print("\nNO UPLINK AVAILABLE.", file=out)
        for p, m, d in down:
            print(_red(f"  {p:18} {d}", out), file=out)
            print(f"  {'':18} fix: {fix_hint(p, m, '')}", file=out)
        print("\nFix one of the above, choose one with --provider, or run "
              "--debug for offline test replies.", file=out)
        raise SystemExit(2)

    if down:
        print("Unavailable: " + "; ".join(f"{p} ({d})" for p, _, d in down), file=out)
    if len(ready) == 1:
        p, m, d = ready[0]
        print(f"UPLINK: {p} {m} - {d}", file=out)
        return p
    keys = [p for p, _, _ in ready]
    default = keys.index(configured) if configured in keys else 0
    options = [(p, f"{p:18} {m:24} {d}") for p, m, d in ready]
    return select("SELECT UPLINK", options, default, input_fn, out)
