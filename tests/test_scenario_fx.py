"""Boot sequences, schematics, sound cues and countdowns for the scenario plugins."""
import builtins
import os

import pytest

from muthur_gpt import scenario_fx as fx
from tests.conftest import FakeTerminal
from tests.test_scenario_plugins import load, ask

SCENARIO_PLUGINS = ["venator", "montero_venator", "montero_greers",
                    "greers_labour", "greers_marshal", "greers_dock"]


class BootTerminal(FakeTerminal):
    """FakeTerminal plus the calls a boot sequence and SimpleMenu make."""
    def __init__(self):
        super().__init__()
        self.sounds = []

    def play_sound(self, name):
        self.sounds.append(name)

    def clear(self): pass
    def wait(self, t): pass
    def print_noise_screen(self, *a, **k): pass
    def print_progress_bar(self, text, *a, **k): self.lines.append(text)
    def print_slow(self, text, speed=None, sound=True): self.lines.append(text)
    def print_header(self, header_override=None): self.lines.append(header_override or "")


def answers(monkeypatch, *replies):
    it = iter(replies)
    monkeypatch.setattr(builtins, "input", lambda *_: next(it))


@pytest.mark.parametrize("name", SCENARIO_PLUGINS)
def test_ascii_resources_exist_and_fit_80_columns(name):
    from muthur_gpt.path_utils import PathResolver
    resolver = PathResolver(name)
    assert resolver.get_ascii_path("BOOT_TEXT"), f"{name} has no BOOT_TEXT"
    root = os.path.join(os.path.dirname(__file__), "..", "muthur_plugins", name,
                        "resources", "ascii")
    for f in os.listdir(root):
        with open(os.path.join(root, f), encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                assert len(line.rstrip("\n")) <= 80, f"{name}/{f}:{n}"


@pytest.mark.parametrize("name", SCENARIO_PLUGINS)
def test_prompt_asks_for_sound_cues(name):
    plugin, _ = load(name, BootTerminal())
    assert "SOUND CUES" in plugin.build_prompt()


def test_sound_tokens_are_stripped_and_played():
    term = BootTerminal()
    reply = fx.play_sound_tokens(term, "<ALARM>SECTION SEALED.")
    assert reply == "SECTION SEALED."
    assert term.sounds == ["horn", "horn", "horn"]


def test_venator_schematics_unlock_with_act_2():
    plugin, _ = load("venator", BootTerminal())
    assert "<IMG:VENATOR_DECK_B>" not in plugin.build_prompt()
    assert "DENIED" in ask(plugin, "show me a map")
    plugin, _ = load("venator", BootTerminal(), act=2)
    assert "<IMG:VENATOR_DECK_B>" in plugin.build_prompt()
    assert "<IMG:VENATOR_DECK_B>" in ask(plugin, "show me a map")


def test_venator_reactor_countdown_ticks_and_alarms():
    term = BootTerminal()
    plugin, config = load("venator", term, self_destruct_armed=True, self_destruct_rounds=2)
    plugin.draw_secondary_header()
    assert "REACTOR CRITICAL T-2" in term.lines[-1]
    plugin.filter_bot_reply("ACKNOWLEDGED.")
    assert config["self_destruct_rounds"] == 1
    plugin.filter_bot_reply("ACKNOWLEDGED.")
    assert config["self_destruct_rounds"] == 0 and "horn" in term.sounds
    plugin.draw_secondary_header()
    assert "REACTOR OVERLOAD" in term.lines[-1]


def test_venator_intro_runs_bios_on_emergency_power(monkeypatch):
    term = BootTerminal()
    plugin, _ = load("venator", term)
    # BIOS: choose AUGUR, launch it; then accept the USCM warning
    answers(monkeypatch, "1", "y", "y")
    plugin.play_intro()
    assert "USCM TACTICAL BIOS 4.1.77" in term.lines
    assert any("USS VENATOR" in l for l in term.lines)


def test_venator_intro_skips_bios_on_main_power(monkeypatch):
    term = BootTerminal()
    plugin, _ = load("venator", term, main_power=True)
    answers(monkeypatch, "y")
    plugin.play_intro()
    assert "USCM TACTICAL BIOS 4.1.77" not in term.lines


@pytest.mark.parametrize("name,replies", [
    ("montero_venator", ("y",)),
    ("montero_greers", ("y",)),
    ("greers_labour", ("y",)),
    ("greers_marshal", ("y",)),
    ("greers_dock", ()),
])
def test_intros_boot(monkeypatch, name, replies):
    term = BootTerminal()
    plugin, _ = load(name, term)
    answers(monkeypatch, *replies)
    plugin.play_intro()
    assert "boot" in term.sounds
    assert any("INTERFACE READY" in l for l in term.lines)


def test_montero_venator_sensor_image_after_identification():
    plugin, _ = load("montero_venator", BootTerminal())
    assert "VENATOR_PROFILE" not in plugin.build_prompt()
    plugin, _ = load("montero_venator", BootTerminal(), beacon_identified=True)
    assert "<IMG:VENATOR_PROFILE>" in plugin.build_prompt()
    assert "<IMG:VENATOR_PROFILE>" in ask(plugin, "show sensor image")


def test_abel_codes():
    plugin, _ = load("greers_labour", BootTerminal())
    prompt = plugin.build_prompt()
    assert "THEDUS-7" in prompt and "NEVER reveal it" in prompt
    assert ask(plugin, "code THEDUS-7") == "COLONIAL MARSHAL CODE RECEIVED. VERIFYING."
    assert "<IMG:GREERS_COLONY>" in ask(plugin, "colony map")


def test_dock_auto_countdown_is_opt_in():
    plugin, config = load("greers_dock", BootTerminal(), shuttle_minutes=5)
    plugin.filter_bot_reply("OK.")
    assert config["shuttle_minutes"] == 5
    plugin, config = load("greers_dock", BootTerminal(), shuttle_minutes=5, auto_countdown=True)
    plugin.filter_bot_reply("OK.")
    assert config["shuttle_minutes"] == 4
