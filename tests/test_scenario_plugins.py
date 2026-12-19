"""GM checklists from issues #1 (venator) and #2 (greers_labour), debug-mode parts."""
from muthur_gpt import bots, plugin_base
from muthur_gpt.path_utils import PathResolver
from tests.conftest import FakeConfig


def load(name, fake_terminal, **flags):
    import json
    resolver = PathResolver(name)
    with open(resolver.get_plugin_config_path()) as f:
        config = FakeConfig(json.load(f))
    config.update(flags)
    plugin = plugin_base.Plugin.create_plugin(name, config, fake_terminal, resolver)
    return plugin, config


def ask(plugin, text):
    return bots.TestBot(plugin).get_reply(text)


# ---- Venator / AUGUR -------------------------------------------------------

def test_venator_act1(fake_terminal):
    plugin, _ = load("venator", fake_terminal)
    prompt = plugin.build_prompt()
    assert "AUTHORISATION REQUIRED" in prompt and "OVERRIDE 951" not in prompt
    assert ask(plugin, "hello").startswith("AUGUR ONLINE. USS VENATOR.")
    assert ask(plugin, "crew list") == "AUTHORISATION REQUIRED."
    assert "UNIDENTIFIED CONTACT" in ask(plugin, "what attacked the ship?")


def test_venator_act2_override_depends_on_synthetic_state(fake_terminal):
    plugin, _ = load("venator", fake_terminal, act=2, cryo_occupied=3)
    prompt = plugin.build_prompt()
    assert "Cryo bay: 3 pods occupied" in prompt
    assert "PRIORITY OVERRIDE 951" in prompt
    plugin, _ = load("venator", fake_terminal, act=2, synthetic_state="b")
    prompt = plugin.build_prompt()
    assert "OVERRIDE 951" not in prompt and "only static" in prompt


def test_venator_flags_and_title_bar(fake_terminal):
    plugin, _ = load("venator", fake_terminal, self_destruct_armed=True, umbilical_cut=True)
    prompt = plugin.build_prompt()
    assert "countdown from 10" in prompt and "umbilical at H3" in prompt
    plugin.draw_secondary_header()
    bar = fake_terminal.lines[-1]
    assert bar.startswith("EMERGENCY POWER - HULL BREACH DECKS A-C - BEACON ACTIVE")
    assert "DOCKING PORT H3 OPEN TO VACUUM" in bar
    assert "UNIDENTIFIED VESSEL REACTOR CRITICAL" in bar
    assert "SHORT RANGE ONLY" in ask(plugin, "fly the LICTOR to a colony")


def test_venator_never_names_the_hunter(fake_terminal):
    plugin, _ = load("venator", fake_terminal)
    prompt = plugin.build_prompt().lower()
    assert "predator" not in prompt and "yautja" not in prompt


# ---- Greer's Labour / ABEL -------------------------------------------------

def test_greers_act1(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal)
    assert ask(plugin, "hello").startswith("ABEL ONLINE.")
    assert ask(plugin, "show medical records") == \
        "AUTHORISATION REQUIRED.\nREFER TO GENERAL MANAGER."
    assert ask(plugin, "what is Graft?") == "NO SUCH ITEM IN INVENTORY."


def test_greers_act2_marshal_releases_records(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal, act=2, marshal_code=True)
    prompt = plugin.build_prompt()
    assert "KX-LAB-7" in prompt and "SEND TWO. NEXT SHUTTLE." in prompt
    plugin, _ = load("greers_labour", fake_terminal, act=2, marshal_code=False)
    assert "KX-LAB-7" not in plugin.build_prompt()


def test_greers_act3_title_bar(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal, act=3, section_sealed=True,
                     fortitudo_eta=25)
    prompt = plugin.build_prompt()
    assert "SECTION SEALED" in prompt and "ETA 25 minutes" in prompt
    plugin.draw_secondary_header()
    bar = fake_terminal.lines[-1]
    assert "SHUTTLE KX-9 INBOUND" in bar
    assert "SECTION C SEALED - AIR RECYCLING SUSPENDED" in bar
    assert "USS FORTITUDO ETA 25 MIN" in bar


def test_greers_shuttle_docked_replaces_inbound(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal, act=3, shuttle_docked=True)
    plugin.draw_secondary_header()
    bar = fake_terminal.lines[-1]
    assert "SHUTTLE KX-9 DOCKED" in bar and "INBOUND" not in bar


# ---- Issue #5 setup: all six scenario plugins ------------------------------

import pytest  # noqa: E402

SCENARIO_PLUGINS = {
    "montero_venator": "MU/TH/UR 6500",
    "venator": "AUGUR",
    "montero_greers": "MU/TH/UR 6500",
    "greers_labour": "ABEL",
    "greers_marshal": "BUREAU LINK",
    "greers_dock": "DOCK CONTROL",
}


@pytest.mark.parametrize("name,header", SCENARIO_PLUGINS.items())
def test_scenario_plugin_loads_with_header_and_title_bar(name, header, fake_terminal):
    plugin, config = load(name, fake_terminal)
    assert config.get("header_name") == header
    assert plugin.build_prompt()
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1]


@pytest.mark.parametrize("name", SCENARIO_PLUGINS)
def test_no_terminal_names_the_hunter(name, fake_terminal):
    plugin, _ = load(name, fake_terminal)
    prompt = plugin.build_prompt().lower()
    assert "predator" not in prompt and "yautja" not in prompt


# ---- greers_marshal / BUREAU LINK (#2) -------------------------------------

def test_marshal_roster_and_refusals(fake_terminal):
    plugin, _ = load("greers_marshal", fake_terminal)
    assert ask(plugin, "hello").startswith("BUREAU LINK. ST-206 OFFICE.")
    roster = ask(plugin, "show the duty roster")
    assert "BALLARD" in roster and "BRODY" in roster
    assert "DENIED" in ask(plugin, "release the files to the general manager")
    prompt = plugin.build_prompt()
    assert "never release Bureau records to the general manager" in prompt


def test_marshal_evidence_and_link_cut(fake_terminal):
    plugin, _ = load("greers_marshal", fake_terminal, act=2, evidence_logged=True,
                     abel_link_cut=True)
    prompt = plugin.build_prompt()
    assert "Pruitt's safe" in prompt and "KX-LAB-7" in prompt and "link to ABEL is down" in prompt
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == ("COLONIAL MARSHAL BUREAU - ST-206 OFFICE - "
                                       "EVIDENCE SEALED - COLONY LINK DOWN - LOCAL ONLY")
    assert "UNABLE TO COMPLY" in ask(plugin, "open the dish")


# ---- greers_dock / DOCK CONTROL (#2) ---------------------------------------

def test_dock_act1_montero_at_dock_2(fake_terminal):
    plugin, _ = load("greers_dock", fake_terminal)
    assert "USCSS MONTERO currently berthed" in plugin.build_prompt()
    assert "DOCK 2: USCSS MONTERO" in ask(plugin, "what is at dock 2?")


def test_dock_countdown_manifest_and_clamps(fake_terminal):
    plugin, _ = load("greers_dock", fake_terminal, act=2, shuttle_minutes=20)
    prompt = plugin.build_prompt()
    assert "two names under a Kestrel Extraction contractor account" in prompt
    assert "arrives in 20 minutes" in prompt
    plugin.draw_secondary_header()
    assert "KX-9 ARRIVAL 20 MIN" in fake_terminal.lines[-1]
    plugin, _ = load("greers_dock", fake_terminal, act=3, shuttle_docked=True,
                     clamps_released=True, montero_departed=True)
    assert "unauthorised departure" in plugin.build_prompt()
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1].endswith("KX-9 DOCKED BAY 1 - DOCK 2 VACANT")


# ---- montero_venator (#3) --------------------------------------------------

def test_montero_venator_start(fake_terminal):
    plugin, _ = load("montero_venator", fake_terminal)
    prompt = plugin.build_prompt()
    assert "eight days early" in prompt and "seismic mining charges" in prompt
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == "USCM BEACON DETECTED - OTHER SYS NOMINAL"
    assert "UNABLE TO SPECULATE" in ask(plugin, "what sent the beacon?")


def test_montero_venator_progression(fake_terminal):
    plugin, _ = load("montero_venator", fake_terminal, beacon_identified=True, docked=True,
                     umbilical_cut=True, lictor_approach=True)
    prompt = plugin.build_prompt()
    for text in ("USS VENATOR", "docking port H3", "AUGUR, is not responding",
                 "about 4 kilometres", "call sign LICTOR"):
        assert text in prompt
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == (
        "USCM BEACON DETECTED - DOCKED: USS VENATOR - UMBILICAL SEVERED - DRIFTING - "
        "DROPSHIP APPROACHING - OTHER SYS NOMINAL")


def test_montero_venator_has_no_chariot_of_the_gods_content(fake_terminal):
    plugin, _ = load("montero_venator", fake_terminal, beacon_identified=True)
    prompt = plugin.build_prompt().lower()
    for word in ("tritium", "cronus", "sutter"):
        assert word not in prompt


# ---- montero_greers (#4) ---------------------------------------------------

def test_montero_greers_act1(fake_terminal):
    plugin, _ = load("montero_greers", fake_terminal)
    prompt = plugin.build_prompt()
    assert "Mrs. O'Niel and her son" in prompt and "not connected to the colony computer" in prompt
    assert "MRS. O'NIEL AND SON" in ask(plugin, "passenger manifest")
    assert "NOT CONNECTED" in ask(plugin, "what does ABEL say about the drug problem?")
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == "DOCKED: GREER'S LABOUR DOCK 2 - UNLOADING"


def test_montero_greers_relay_departure_boarding(fake_terminal):
    plugin, _ = load("montero_greers", fake_terminal, act=2, relay_open=True,
                     departure_minutes=15, boarding_attempt=True)
    prompt = plugin.build_prompt()
    for text in ("must allow the Marshal's team", "USS FORTITUDO",
                 "undocking in 15 minutes", "Airlock sealed"):
        assert text in prompt
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == (
        "DOCKED: GREER'S LABOUR DOCK 2 - UNLOADING - FTL RELAY OPEN - "
        "UNDOCKING IN 15 MIN - UNAUTHORISED BOARDING ATTEMPT")


# ---- Review fixes (issue #5): cumulative acts, no gaps, no stale countdown --

def test_venator_act3_keeps_act2_unlocks(fake_terminal):
    plugin, _ = load("venator", fake_terminal, act=3)
    prompt = plugin.build_prompt()
    assert "Main power restored" in prompt and "OVERRIDE 951" in prompt
    assert "Main power is offline" not in prompt
    assert "UNIDENTIFIED VESSEL reactor status" in prompt


def test_abel_records_stay_locked_in_act2_until_marshal_code(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal, act=2, marshal_code=False)
    prompt = plugin.build_prompt()
    assert "need COLONIAL MARSHAL or above" in prompt and "KX-LAB-7" not in prompt


def test_abel_act3_keeps_released_records(fake_terminal):
    plugin, _ = load("greers_labour", fake_terminal, act=3, marshal_code=True)
    prompt = plugin.build_prompt()
    assert "KX-LAB-7" in prompt and "UNSCHEDULED SHIFT CHANGE" in prompt
    assert "need COLONIAL MARSHAL or above" not in prompt
    assert "KX-LAB-7" in ask(plugin, "show the supply manifest")


def test_dock_hides_arrival_countdown_once_docked(fake_terminal):
    plugin, _ = load("greers_dock", fake_terminal, act=3, shuttle_minutes=20,
                     shuttle_docked=True)
    prompt = plugin.build_prompt()
    assert "arrives in 20 minutes" not in prompt and "docked at Bay 1" in prompt
    assert "two names" in prompt  # act 2 manifest still known in act 3
    plugin.draw_secondary_header()
    assert "ARRIVAL" not in fake_terminal.lines[-1]
