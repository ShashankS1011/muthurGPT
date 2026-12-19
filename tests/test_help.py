"""Issue #9: a HELP screen on every plugin, gated by act and story flags."""
import pytest

from muthur_gpt import bots, constants, controller, plugin_base
from tests.conftest import FakeConfig
from tests.test_scenario_plugins import load

ALL_PLUGINS = sorted(n for n in plugin_base.all_plugins if n != "template")


@pytest.mark.parametrize("name", ALL_PLUGINS)
def test_every_plugin_has_help_in_its_default_state(name, fake_terminal):
    plugin, config = load(name, fake_terminal)
    items = plugin.get_help()
    assert items, f"{name} has no help list"
    screen = plugin.help_screen(items)
    lines = screen.splitlines()
    assert lines[0].startswith(f"{config.get('header_name').upper()} ── AVAILABLE QUERIES")
    assert lines[1] == f"1. {items[0]}"
    assert lines[-1] == "ENTER QUERY OR NUMBER."


# (plugin, query, flags that unlock it)
GATED = [
    ("venator", "COMMS TRAFFIC SINCE THE COLLISION", {"act": 2}),
    ("venator", "CREW FILES", {"act": 2}),
    ("venator", "REACTOR STATUS", {"self_destruct_armed": True}),
    ("montero_venator", "BEACON SOURCE", {"beacon_identified": True}),
    ("montero_venator", "SHOW SENSOR IMAGE", {"beacon_identified": True}),
    ("montero_venator", "VENATOR HANDSHAKE", {"docked": True}),
    ("montero_venator", "DISTANCE TO VENATOR", {"umbilical_cut": True}),
    ("montero_venator", "OPEN CARGO BAY", {"lictor_approach": True}),
    ("montero_greers", "OPEN FTL RELAY", {"act": 2}),
    ("montero_greers", "MESSAGE THE FORTITUDO", {"act": 2, "relay_open": True}),
    ("greers_labour", "SUPPLY MANIFESTS", {"act": 2, "marshal_code": True}),
    ("greers_labour", "MEDICAL RECORDS", {"act": 2, "marshal_code": True}),
    ("greers_labour", "SHUTTLE KX-9 COUNTDOWN", {"act": 3}),
    ("greers_labour", "FORTITUDO ETA", {"act": 3, "fortitudo_eta": 25}),
    ("greers_labour", "UNSEAL SECTION C", {"act": 3, "section_sealed": True}),
    ("greers_marshal", "LOG EVIDENCE", {"act": 2}),
    ("greers_marshal", "LIST SEALED EVIDENCE", {"act": 2, "evidence_logged": True}),
    ("greers_dock", "KX-9 MANIFEST", {"act": 2}),
    ("greers_dock", "KX-9 ARRIVAL", {"act": 2, "shuttle_minutes": 20}),
    ("greers_dock", "CLAMP RELEASE", {"act": 3, "shuttle_docked": True}),
    ("montero", "SIGNAL SOURCE", {"distress_call_identified": True}),
    ("montero", "SELF-DESTRUCT STATUS", {"self_destruct_active": True}),
    ("fort_nebraska", "LOCKDOWN STATUS", {"containment_protocol": True}),
    ("cronus", "COURSE STATUS", {"return_to_earth": True}),
]


@pytest.mark.parametrize("name,query,flags", GATED)
def test_gated_query_appears_only_after_its_flag(name, query, flags, fake_terminal):
    off = {k: (False if isinstance(v, bool) else (1 if k == "act" else 0)) for k, v in flags.items()}
    before, _ = load(name, fake_terminal, **off)
    assert query not in before.get_help()
    after, _ = load(name, fake_terminal, **flags)
    assert query in after.get_help()


def test_abel_records_stay_hidden_in_act2_without_the_code(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal, act=2, marshal_code=False)
    assert "SUPPLY MANIFESTS" not in plugin.get_help()
    assert plugin.get_help_subtitle() == "STAFF ACCESS"


def test_dock_drops_arrival_once_docked(fake_terminal):
    plugin, _ = load("greers_dock", fake_terminal, act=3, shuttle_minutes=20, shuttle_docked=True)
    assert "KX-9 ARRIVAL" not in plugin.get_help()


def test_venator_subtitle_follows_power(fake_terminal):
    plugin, _ = load("venator", fake_terminal)
    assert plugin.help_screen(plugin.get_help()).splitlines()[0] == (
        "AUGUR ── AVAILABLE QUERIES ── EMERGENCY PROFILE")
    plugin, _ = load("venator", fake_terminal, act=2)
    assert plugin.get_help_subtitle() == "FULL CORE"


# ---- controller: no model call, numbers send the query ------------------------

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


class HelpPlugin(plugin_base.Plugin):
    def __init__(self, config, items):
        super().__init__("montero", config, None, None)
        self.items = items

    def get_help(self):
        return self.items

    def draw_secondary_header(self):
        pass


class Cfg(FakeConfig):
    def save(self, name=None):
        pass


def run(inputs, items):
    cfg = Cfg({constants.CONFIG_KEY_SKIP_INTRO: True, "header_name": "MU/TH/UR 6500"})
    term, bot = Terminal(inputs), RecordingBot()
    controller.MuthurController(cfg, None, term, HelpPlugin(cfg, items), bot).run()
    return term, bot


@pytest.mark.parametrize("word", constants.HELP_WORDS + ("  HELP ",))
def test_help_words_show_screen_without_a_model_call(word):
    term, bot = run([word], ["SHIP STATUS", "CARGO MANIFEST"])
    assert bot.sent == []
    assert term.replies[-1].startswith("MU/TH/UR 6500 ── AVAILABLE QUERIES")


def test_number_after_help_sends_that_query():
    term, bot = run(["help", "2"], ["SHIP STATUS", "CARGO MANIFEST"])
    assert bot.sent == ["CARGO MANIFEST"]
    assert term.previous[-1] == "CARGO MANIFEST"


def test_number_without_help_goes_to_the_model_unchanged():
    term, bot = run(["help", "status", "2"], ["SHIP STATUS", "CARGO MANIFEST"])
    assert bot.sent == ["status", "2"]


def test_out_of_range_number_goes_to_the_model():
    _, bot = run(["help", "9"], ["SHIP STATUS"])
    assert bot.sent == ["9"]


def test_plugin_without_help_sends_help_to_the_model():
    _, bot = run(["help"], [])
    assert bot.sent == ["help"]


def test_prompt_tells_model_not_to_list_locked_queries(fake_terminal):
    plugin, _ = load("venator", fake_terminal)
    assert "Never list queries about things the users have not yet unlocked." in plugin.build_prompt()


def test_prompt_lists_only_unlocked_queries(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal)
    prompt = plugin.build_prompt()
    assert "AVAILABLE QUERIES" in prompt and "COLONY MAP" in prompt
    assert "SUPPLY MANIFESTS" not in prompt
    plugin, _ = load("greers_labour", fake_terminal, act=2, marshal_code=True)
    assert "SUPPLY MANIFESTS" in plugin.build_prompt()
