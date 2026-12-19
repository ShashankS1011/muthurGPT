from muthur_gpt import bots, constants, controller
from muthur_gpt.llm_settings import ProviderSettings
from tests.conftest import FakeConfig


class FailingBot(bots.ChatBot):
    def __init__(self, refused=False):
        super().__init__("SYS")
        self.refused = refused

    def _complete(self, messages):
        raise bots.ProviderError("boom", refused=self.refused)


class Plugin:
    def get_name(self):
        return "montero"

    def build_prompt(self):
        return "NEW PROMPT"


def make_controller(bot, settings=None, config=None):
    return controller.MuthurController(
        config or FakeConfig(), None, None, Plugin(), bot, settings=settings)


def test_provider_failure_becomes_in_character_line():
    c = make_controller(FailingBot())
    assert c.get_bot_reply("status") == constants.ERROR_LINE_UPLINK


def test_refusal_line():
    c = make_controller(FailingBot(refused=True))
    assert c.get_bot_reply("status") == constants.ERROR_LINE_REFUSED


def test_reload_keeps_provider_and_history(monkeypatch):
    built = {}

    def fake_create(prompt, settings):
        built["prompt"], built["settings"] = prompt, settings
        return bots.TestBot(Plugin())

    monkeypatch.setattr(bots, "create_provider_bot", fake_create)
    settings = ProviderSettings(provider="anthropic", model="claude-opus-5-5")
    old = bots.TestBot(Plugin())
    old.history = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}]
    c = make_controller(old, settings=settings)
    c.reload_bot()
    assert built == {"prompt": "NEW PROMPT", "settings": settings}
    assert c.bot.history == old.history


def test_reload_stays_in_debug_when_started_with_debug_flag(monkeypatch):
    from types import SimpleNamespace

    def boom(*a, **k):
        raise AssertionError("must not build a real provider bot in --debug")

    monkeypatch.setattr(bots, "create_provider_bot", boom)
    c = make_controller(bots.TestBot(Plugin()))
    c.args = SimpleNamespace(debug=True)
    c.reload_bot()
    assert isinstance(c.bot, bots.TestBot)


def test_eof_during_boot_menu_ends_session_cleanly(capsys):
    class IntroPlugin(Plugin):
        def play_intro(self):
            raise EOFError  # a BIOS menu hitting end of input

    class Term:
        def clear(self):
            pass

    saved = {}

    class Cfg(FakeConfig):
        def save(self, name):
            saved["name"] = name

    c = controller.MuthurController(Cfg(), None, Term(), IntroPlugin(), bots.TestBot(Plugin()))
    c.run()
    assert "Session ended." in capsys.readouterr().out
    assert saved["name"].startswith("montero_")
