"""Issue #11: exit in plain words, with an in-character confirm."""
import json
import os

import pytest

from muthur_gpt import app_config, bots, constants, controller, plugin_base
from tests.conftest import FakeConfig


class RecordingBot(bots.ChatBot):
    def __init__(self):
        super().__init__("SYS")
        self.sent = []

    def _complete(self, messages):
        self.sent.append(messages[-1]["content"])
        return "ACK."


class Terminal:
    def __init__(self, inputs):
        self.inputs = list(inputs)
        self.replies = []
        self.previous = []

    def clear(self):
        pass

    def print_header(self, *a, **k):
        pass

    def print_previous_input(self, text):
        self.previous.append(text)

    def print_reply(self, text):
        self.replies.append(text)

    def get_input(self, *a, **k):
        if not self.inputs:
            raise EOFError
        return self.inputs.pop(0)


class ExitPlugin(plugin_base.Plugin):
    def __init__(self, config, refusal=""):
        super().__init__("montero", config, None, None)
        self.refusal = refusal

    def draw_secondary_header(self):
        pass

    def get_exit_refusal(self):
        return self.refusal


class Cfg(FakeConfig):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.saved = []

    def save(self, name=None):
        self.saved.append(name)


def run(inputs, refusal="", **config):
    cfg = Cfg({constants.CONFIG_KEY_SKIP_INTRO: True,
               "header_name": "MU/TH/UR 6500", **config})
    term, bot = Terminal(inputs), RecordingBot()
    controller.MuthurController(
        cfg, None, term, ExitPlugin(cfg, refusal), bot).run()
    return term, bot, cfg


@pytest.mark.parametrize(
    "word", constants.DEFAULT_EXIT_WORDS + ("  LOG   OFF. ", "Log Off!"))
def test_exit_phrase_asks_then_y_ends_and_saves(word):
    term, bot, cfg = run([word, "y"])
    assert bot.sent == []  # no model call
    assert constants.EXIT_CONFIRM_PROMPT in term.replies
    assert term.replies[-1] == constants.EXIT_SIGN_OFF
    assert len(cfg.saved) == 1
    assert cfg.saved[0].startswith("montero_")


@pytest.mark.parametrize("answer", ["Y", " y "])
def test_confirm_accepts_y_in_any_case(answer):
    term, bot, cfg = run(["end session", answer])
    assert bot.sent == []
    assert term.replies[-1] == constants.EXIT_SIGN_OFF
    assert len(cfg.saved) == 1


@pytest.mark.parametrize("answer", ["n", "", "yes", "status"])
def test_anything_but_y_returns_to_the_prompt(answer):
    # The answer is spent on the confirm, not sent as a query; the next
    # input is. The one save is the Ctrl-D (EOF) at the end.
    term, bot, cfg = run(["quit", answer, "ship status"])
    assert constants.EXIT_CONFIRM_PROMPT in term.replies
    assert constants.EXIT_SIGN_OFF not in term.replies
    assert bot.sent == ["ship status"]
    assert len(cfg.saved) == 1


@pytest.mark.parametrize("query", ["should we quit", "quit the reactor"])
def test_query_containing_an_exit_phrase_goes_to_the_model(query):
    term, bot, _ = run([query])
    assert bot.sent == [query]
    assert constants.EXIT_CONFIRM_PROMPT not in term.replies


def test_exit_words_are_configurable_and_replace_the_defaults():
    term, bot, cfg = run(["beam me up", "y"], exit_words=["Beam Me Up"])
    assert bot.sent == []
    assert term.replies[-1] == constants.EXIT_SIGN_OFF
    assert len(cfg.saved) == 1

    term, bot, _ = run(["quit"], exit_words=["beam me up"])
    assert bot.sent == ["quit"]
    assert constants.EXIT_CONFIRM_PROMPT not in term.replies


def test_empty_exit_words_turns_plain_words_exit_off():
    term, bot, _ = run(["log off"], exit_words=[])
    assert bot.sent == ["log off"]
    assert constants.EXIT_CONFIRM_PROMPT not in term.replies


def test_plugin_can_refuse_the_exit():
    refusal = "LOGOFF DENIED. LOCKDOWN IN EFFECT."
    term, bot, cfg = run(["log off", "ship status"], refusal=refusal)
    assert refusal in term.replies
    assert constants.EXIT_CONFIRM_PROMPT not in term.replies
    assert constants.EXIT_SIGN_OFF not in term.replies
    assert bot.sent == ["ship status"]  # back at the prompt, no model call to exit
    assert len(cfg.saved) == 1  # only the Ctrl-D (EOF) save


def test_plugins_allow_exit_by_default():
    plugin = plugin_base.Plugin("montero", FakeConfig(), None, None)
    assert plugin.get_exit_refusal() == ""


def test_bang_exit_signs_off_and_saves_without_a_model_call():
    term, bot, cfg = run(["!exit"])
    assert bot.sent == []
    assert constants.EXIT_CONFIRM_PROMPT not in term.replies
    assert term.replies[-1] == constants.EXIT_SIGN_OFF
    assert len(cfg.saved) == 1
    assert cfg.saved[0].startswith("montero_")


def test_bang_exit_is_not_refused_by_a_plugin():
    # !exit is the GM's way out when the players are stuck at the terminal.
    term, bot, cfg = run(
        ["!exit"], refusal="LOGOFF DENIED. LOCKDOWN IN EFFECT.")
    assert bot.sent == []
    assert term.replies[-1] == constants.EXIT_SIGN_OFF
    assert len(cfg.saved) == 1


def test_shipped_config_lists_the_default_exit_words():
    root = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
    with open(os.path.join(root, "config.json"), encoding="utf-8") as f:
        shipped = json.load(f)
    assert shipped["exit_words"] == list(constants.DEFAULT_EXIT_WORDS)
    # Runtime setting: read from config.json, never stored in a save file
    assert "exit_words" in app_config.RUNTIME_KEYS
