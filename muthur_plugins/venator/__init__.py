from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin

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

    def __init__(self, config, terminal, path_resolver):
        super().__init__(VenatorPlugin.NAME, config, terminal, path_resolver)

    def draw_secondary_header(self):
        title_bar = [
            "MAIN POWER" if self.config.get("main_power") else "EMERGENCY POWER",
            "HULL BREACH DECKS A-C",
            "BEACON ACTIVE",
        ]
        if self.config.get("umbilical_cut"):
            title_bar.append("DOCKING PORT H3 OPEN TO VACUUM")
        if self.config.get("self_destruct_armed"):
            title_bar.append("UNIDENTIFIED VESSEL REACTOR CRITICAL")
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
        return prompt + "".join("\n" + u for u in updates)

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
        if "lictor" in text or "dropship" in text:
            return "UD-4 CHEYENNE LICTOR.\nSHORT RANGE ONLY.\nDESTINATION OUT OF RANGE."
        if "reactor" in text and self.config.get("self_destruct_armed"):
            return "UNIDENTIFIED VESSEL REACTOR CRITICAL.\nOVERLOAD IN 10 ROUNDS.\nEVACUATE TO LICTOR."
        return ""
