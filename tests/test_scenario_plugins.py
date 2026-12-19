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
