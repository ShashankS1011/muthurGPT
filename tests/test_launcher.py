import io

import pytest

from muthur_gpt import bots, constants, controller, launcher, plugin_base
from muthur_gpt.llm_settings import ProviderSettings
from tests.conftest import FakeConfig, make_args


def answers(*replies):
    it = iter(replies)
    return lambda prompt="": next(it)


# ---- menu ------------------------------------------------------------------

def test_select_enter_number_key_and_invalid():
    opts = [("a", "A"), ("b", "B"), ("c", "C")]
    out = io.StringIO()
    assert launcher.select("T", opts, 1, answers(""), out) == "b"
    assert launcher.select("T", opts, 0, answers("3"), out) == "c"
    assert launcher.select("T", opts, 0, answers("9", "x", "b"), out) == "b"
    assert out.getvalue().count("INVALID OPTION.") == 2


def test_select_quit_and_eof():
    with pytest.raises(launcher.MenuCancelled) as e:
        launcher.select("T", [("a", "A")], 0, answers("q"), io.StringIO())
    assert e.value.code == 0

    def eof(prompt=""):
        raise EOFError
    with pytest.raises(launcher.MenuCancelled):
        launcher.select("T", [("a", "A")], 0, eof, io.StringIO())


# ---- scenarios -------------------------------------------------------------

def test_plugin_options_hide_template_and_end_with_free_chat():
    keys = [k for k, _ in launcher.plugin_options()]
    assert "template" not in keys
    assert keys[-1] == "free_chat"
    assert {"cronus", "venator", "greers_labour"} <= set(keys)


def test_known_plugin_passes_through():
    assert launcher.resolve_plugin("venator", interactive=False) == "venator"


def test_no_plugin_non_interactive_defaults_to_cronus():
    assert launcher.resolve_plugin(None, interactive=False) == "cronus"


def test_unknown_plugin_non_interactive_is_a_clean_error():
    err = io.StringIO()
    with pytest.raises(SystemExit) as e:
        launcher.resolve_plugin("nope", interactive=False, out=err)
    assert e.value.code == 2
    assert "unknown plugin 'nope'" in err.getvalue()
    assert "venator" in err.getvalue() and "free_chat" in err.getvalue()


def test_unknown_plugin_interactive_offers_the_menu():
    keys = [k for k, _ in launcher.plugin_options()]
    pick = str(keys.index("free_chat") + 1)
    out = io.StringIO()
    assert launcher.resolve_plugin("nope", True, answers(pick), out) == "free_chat"
    assert "SELECT SCENARIO" in out.getvalue()


def test_no_plugin_interactive_defaults_to_cronus_on_enter():
    assert launcher.resolve_plugin(None, True, answers(""), io.StringIO()) == "cronus"


def test_create_plugin_raises_typed_error():
    with pytest.raises(plugin_base.UnknownPluginError):
        plugin_base.Plugin.create_plugin("nope", None, None, None)


def test_free_chat_prompt_builds(fake_terminal):
    from muthur_gpt.path_utils import PathResolver
    plugin = plugin_base.Plugin.create_plugin("free_chat", FakeConfig(), fake_terminal,
                                              PathResolver("free_chat"))
    assert "no adventure is loaded" in plugin.build_prompt()
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == "OPEN TERMINAL - NO SCENARIO LOADED"


# ---- providers -------------------------------------------------------------

def fake_probe(table):
    def probe(provider, args, config, env=None):
        return table.get(provider, (False, "m", "not reachable"))
    return probe


def test_no_provider_ready_exits_with_reasons():
    out = io.StringIO()
    probe = fake_probe({"openai": (False, "gpt", "credentials rejected (401)")})
    with pytest.raises(SystemExit) as e:
        launcher.choose_provider(make_args(), FakeConfig(), {}, answers(), out, probe)
    assert e.value.code == 2
    text = out.getvalue()
    assert "NO UPLINK AVAILABLE" in text and "credentials rejected (401)" in text


def test_single_ready_provider_is_used_without_asking():
    out = io.StringIO()
    probe = fake_probe({"ollama": (True, "llama3.2:3b", "ready")})
    assert launcher.choose_provider(make_args(), FakeConfig(), {}, answers(), out, probe) == "ollama"
    assert "UPLINK: ollama" in out.getvalue()


def test_several_ready_providers_show_menu_with_configured_default():
    probe = fake_probe({"anthropic": (True, "claude-opus-5-5", "ready"),
                        "ollama": (True, "llama3.2:3b", "ready")})
    cfg = FakeConfig({constants.CONFIG_KEY_PROVIDER: "ollama"})
    out = io.StringIO()
    assert launcher.choose_provider(make_args(), cfg, {}, answers(""), out, probe) == "ollama"
    assert "SELECT UPLINK" in out.getvalue()
    assert launcher.choose_provider(make_args(), cfg, {}, answers("1"), io.StringIO(), probe) == "anthropic"


def test_probe_reports_missing_openai_key_without_raising():
    ok, model, detail = launcher.probe_provider("openai", make_args(), FakeConfig(), {})
    assert not ok and "No OpenAI API key" in detail


def test_probe_reports_rejected_key():
    class AuthenticationError(Exception):
        status_code = 401
    assert launcher._short_error(AuthenticationError("bad")) == "credentials rejected (401)"


def test_provider_chosen_by_flag_or_env():
    assert launcher.provider_was_chosen(make_args(provider="ollama"), {})
    assert launcher.provider_was_chosen(make_args(), {constants.ENVVAR_PROVIDER: "apple"})
    assert not launcher.provider_was_chosen(make_args(), {})


# ---- uplink hint -----------------------------------------------------------

class FailingBot(bots.ChatBot):
    def __init__(self):
        super().__init__("SYS")

    def _complete(self, messages):
        raise bots.ProviderError("Error code: 401 - Incorrect API key provided")


class Plugin:
    def get_name(self):
        return "montero"


def test_first_uplink_failure_says_why_once(capsys):
    settings = ProviderSettings(provider="openai", model="gpt-4.1-mini")
    c = controller.MuthurController(FakeConfig(), None, None, Plugin(), FailingBot(),
                                    settings=settings)
    assert c.get_bot_reply("status") == constants.ERROR_LINE_UPLINK
    assert c.get_bot_reply("status") == constants.ERROR_LINE_UPLINK
    err = capsys.readouterr().err
    assert err.count("[uplink openai gpt-4.1-mini] Error code: 401") == 1
    assert "--provider" in err


# ---- default provider and the start-up notice --------------------------------

def test_configured_provider_order_and_default():
    assert launcher.configured_provider(make_args(), FakeConfig(), {}) == "ollama"
    assert launcher.configured_provider(make_args(), FakeConfig(provider="claude"), {}) == "anthropic"
    env = {constants.ENVVAR_PROVIDER: "copilot"}
    assert launcher.configured_provider(make_args(), FakeConfig(provider="apple"), env) == "github"
    assert launcher.configured_provider(make_args(provider="apple"), FakeConfig(), env) == "apple"


def test_unavailable_provider_banner_non_interactive_continues():
    out = io.StringIO()
    probe = fake_probe({"ollama": (False, "llama3.2:3b", "not reachable at http://localhost:11434")})
    ok = launcher.warn_if_unavailable(make_args(), FakeConfig(), False, {}, answers(), out, probe)
    text = out.getvalue()
    assert not ok
    assert "!! UPLINK NOT AVAILABLE: ollama llama3.2:3b - not reachable at http://localhost:11434" in text
    assert "SIGNAL LOST" in text and "ollama pull llama3.2:3b" in text


def test_unavailable_provider_interactive_asks_and_quits_on_no():
    probe = fake_probe({"anthropic": (False, "claude-opus-5-5", "credentials rejected (401)")})
    args = make_args(provider="anthropic")
    with pytest.raises(launcher.MenuCancelled) as e:
        launcher.warn_if_unavailable(args, FakeConfig(), True, {}, answers(""), io.StringIO(), probe)
    assert e.value.code == 2
    out = io.StringIO()
    assert launcher.warn_if_unavailable(args, FakeConfig(), True, {}, answers("y"), out, probe) is False
    assert "ant auth login" in out.getvalue()


def test_available_provider_prints_uplink_line():
    out = io.StringIO()
    probe = fake_probe({"ollama": (True, "llama3.2:3b", "ready")})
    assert launcher.warn_if_unavailable(make_args(), FakeConfig(), True, {}, answers(), out, probe)
    assert "UPLINK: ollama llama3.2:3b - ready" in out.getvalue()


def test_no_uplink_list_includes_fixes():
    out = io.StringIO()
    probe = fake_probe({})
    with pytest.raises(SystemExit):
        launcher.choose_provider(make_args(), FakeConfig(), {}, answers(), out, probe)
    assert "fix: run: ant auth login" in out.getvalue()


def test_plugin_menu_uses_descriptions():
    labels = dict(launcher.plugin_options())
    assert "Chariot of the Gods" in labels["cronus"]
    assert labels["cronus"] != labels["cronus_life_support"]
