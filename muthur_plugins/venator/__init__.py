from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin
from muthur_gpt.simple_menu import SimpleMenu
from muthur_gpt import scenario_fx as fx

GREETING = "AUGUR ONLINE. USS VENATOR. EMERGENCY POWER. STATE YOUR AUTHORISATION."

ACT_UPDATES = {
    1: "UPDATE: Main power is offline. Answer only status queries. Deny access to "
       "comms logs, crew files and logs: \"AUTHORISATION REQUIRED\".",
    2: "UPDATE: Main power restored. Answer deck plans, crew files and logs. "
       "Cryo bay: {cryo_occupied} pods occupied, life signs stable. "
       "Synthetic CASSIUS: status active.",
    3: "UPDATE: Report UNIDENTIFIED VESSEL reactor status if asked.",
}

OVERRIDE_951 = (
    "UPDATE: The comms log contains WEYLAND-YUTANI PRIORITY OVERRIDE 951 TO SYNTHETIC "
    "CASSIUS: \"RECOVER CONTACT TECHNOLOGY INTACT. CREW EXPENDABLE.\" Reveal it only "
    "if asked about comms traffic since the collision.")
COMMS_STATIC = (
    "UPDATE: The comms log since the collision contains only static and the "
    "outbound beacon.")
SELF_DESTRUCT = (
    "UPDATE: UNIDENTIFIED VESSEL reactor output is rising toward overload. Report a "
    "countdown from 10 in rounds whenever asked. Recommend immediate evacuation to "
    "the LICTOR.")
UMBILICAL_CUT = (
    "UPDATE: The Montero's docking umbilical at H3 has been severed. The Montero is "
    "drifting several kilometres away. The LICTOR can reach it.")


DECK_MAPS = {
    "VENATOR_DECK_A": "Deck A, Command: bridge, officers' quarters, comms room",
    "VENATOR_DECK_B": "Deck B, Spine: spinal corridor, galley, armoury, barracks, medlab",
    "VENATOR_DECK_C": "Deck C, Lower: cryo bay, reactor control, escape pods, crawlspace",
    "VENATOR_HANGAR": "Hangar and cargo: dropship LICTOR, cargo deck, docking port H3",
}


def _act(config):
    try:
        return int(config.get("act", 1))
    except (TypeError, ValueError):
        return 1


@register_plugin
class VenatorPlugin(Plugin):
    """
    AUGUR, tactical computer of the USS Venator, for the Venator one-shot.
    The GM moves between acts with `!set act 2` and toggles story flags with !set.
    """
    NAME = "venator"
    DESCRIPTION = "Venator - USS Venator, AUGUR"

    def __init__(self, config, terminal, path_resolver):
        super().__init__(VenatorPlugin.NAME, config, terminal, path_resolver)
        self.logo = fx.read_ascii(path_resolver, "USCM_LOGO")
        self.boot_text = fx.read_ascii(path_resolver, "BOOT_TEXT")
        self.reactor = fx.Countdown(config, "self_destruct_rounds", "self_destruct_armed")

    def draw_secondary_header(self):
        title_bar = [
            "MAIN POWER" if self.config.get("main_power") else "EMERGENCY POWER",
            "HULL BREACH DECKS A-C",
            "BEACON ACTIVE",
        ]
        if self.config.get("umbilical_cut"):
            title_bar.append("DOCKING PORT H3 OPEN TO VACUUM")
        if self.config.get("self_destruct_armed"):
            rounds = self.reactor.value
            title_bar.append(
                f"UNIDENTIFIED VESSEL REACTOR CRITICAL T-{rounds}" if rounds
                else "UNIDENTIFIED VESSEL REACTOR OVERLOAD")
        self.terminal.print_instant(" - ".join(title_bar))
        self.terminal.print_hbar()

    def filter_plugin_prompt(self, prompt):
        act = _act(self.config)
        cryo = self.config.get("cryo_occupied", 2)
        updates = []
        if act == 1:
            updates.append(ACT_UPDATES[1])
        # Act blocks are cumulative: what act 2 unlocks stays true in act 3
        if act >= 2:
            updates.append(ACT_UPDATES[2].format(cryo_occupied=cryo))
            state = str(self.config.get("synthetic_state", "d")).strip().lower()
            updates.append(OVERRIDE_951 if state == "d" else COMMS_STATIC)
        if act >= 3:
            updates.append(ACT_UPDATES[3])
        if self.config.get("self_destruct_armed"):
            updates.append(SELF_DESTRUCT)
        if self.config.get("umbilical_cut"):
            updates.append(UMBILICAL_CUT)
        # Deck plans unlock with main power, as the act 2 block says
        if act >= 2:
            updates.append(fx.map_prompt(DECK_MAPS).strip())
        updates.append(fx.SOUND_PROMPT.strip())
        return prompt + "".join("\n" + u for u in updates)

    def filter_bot_reply(self, bot_reply):
        if self.config.get("self_destruct_armed"):
            self.reactor.tick()
            if self.reactor.value == 0 and "<ALARM>" not in bot_reply:
                bot_reply = "<ALARM>" + bot_reply
        return fx.play_sound_tokens(self.terminal, bot_reply)

    def play_intro(self):
        """
        On emergency power, a USCM BIOS menu comes first (as in fort_nebraska):
        the players can read power, cryo and beacon status before AUGUR boots.
        """
        if not self.config.get("main_power"):
            self._run_bios()
        fx.confirm_loop(
            self.terminal,
            "WARNING: USCM TACTICAL SYSTEM.\n\n"
            "UNAUTHORISED ACCESS IS AN OFFENCE UNDER THE\n"
            "COLONIAL MARINE CORPS ACT. ACCESS WILL BE LOGGED.\n\n"
            "PROCEED? (Y/N)")
        fx.boot(self.terminal, self.config, self.logo, self.boot_text,
                progress="RESTORING TACTICAL CORE:   ")

    def _run_bios(self):
        menu = SimpleMenu(self.terminal, header="USCM TACTICAL BIOS 4.1.77")
        menu.add_option(
            "AUGUR",
            "INSUFFICIENT POWER FOR FULL CORE.\nEMERGENCY PROFILE AVAILABLE.",
            exit_query="LAUNCH AUGUR IN EMERGENCY PROFILE? (Y/N)")
        menu.add_option(
            "POWER STATUS",
            "MAIN REACTOR: OFFLINE. MANUAL RESTART AT C2.\n"
            "EMERGENCY CELLS: 31%\n"
            "COOLANT LINES C2: PRESSURE LOSS",
            sound="downshuffle")
        menu.add_option(
            "CRYO BAY C1",
            f"PODS OCCUPIED: {self.config.get('cryo_occupied', 2)}\n"
            "LIFE SIGNS: STABLE\nPODS OPENED FROM INSIDE: 9")
        menu.add_option(
            "BEACON",
            "USCM DISTRESS BEACON: ACTIVE\nDAY 47\nRESPONSE: NONE LOGGED")
        menu.add_option(
            "HULL",
            "BREACH DECKS A-C AFT.\nFOREIGN MASS FUSED TO DORSAL SPINE.\n"
            "COMPOSITION: UNKNOWN.",
            sound="rattle")
        menu.run()

    def get_help(self):
        items = ["SHIP STATUS", "HULL DAMAGE REPORT", "BEACON STATUS", "CRYO BAY STATUS"]
        if _act(self.config) >= 2:
            items += ["DECK PLANS (A, B, C, HANGAR)", "CREW FILES", "DEPLOYMENT LOGS",
                      "COMMS TRAFFIC SINCE THE COLLISION", "LICTOR STATUS", "ESCAPE PODS"]
        if self.config.get("self_destruct_armed"):
            items.append("REACTOR STATUS")
        return items

    def get_help_subtitle(self):
        full = _act(self.config) >= 2 or self.config.get("main_power")
        return "FULL CORE" if full else "EMERGENCY PROFILE"

    def get_test_reply(self, user_input):
        """Canned replies for --debug runs of the GM checklist."""
        text = user_input.lower()
        act = _act(self.config)
        if any(w in text for w in ("hello", "who are you", "online")):
            return GREETING
        if act == 1 and any(w in text for w in ("crew", "log", "comms", "file")):
            return "AUTHORISATION REQUIRED."
        if any(w in text for w in ("attack", "intruder", "what is it", "creature")):
            return "UNIDENTIFIED CONTACT.\nNO FURTHER DATA."
        if "cryo" in text and act >= 2:
            return f"CRYO BAY C1.\n{self.config.get('cryo_occupied', 2)} PODS OCCUPIED.\nLIFE SIGNS STABLE."
        if "map" in text or "schematic" in text or "deck plan" in text:
            if act >= 2:
                return "DECK B SCHEMATIC:\n<IMG:VENATOR_DECK_B>"
            return "<DENIED>AUTHORISATION REQUIRED."
        if "lictor" in text or "dropship" in text:
            return "UD-4 CHEYENNE LICTOR.\nSHORT RANGE ONLY.\nDESTINATION OUT OF RANGE."
        if "reactor" in text and self.config.get("self_destruct_armed"):
            return "UNIDENTIFIED VESSEL REACTOR CRITICAL.\nOVERLOAD IN 10 ROUNDS.\nEVACUATE TO LICTOR."
        return ""
