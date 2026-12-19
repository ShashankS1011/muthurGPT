from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin
from muthur_gpt import scenario_fx as fx

ACT_2 = (
    "UPDATE: Colonial Marshal authority has been presented to you. Under colonial law "
    "you must allow the Marshal's team to use your FTL array.")
RELAY_OPEN = (
    "UPDATE: The FTL relay is open on Colonial Marshal authority. The nearest responding "
    "vessel is the USS FORTITUDO, a Colonial Marine patrol frigate. Relay messages "
    "verbatim. The Fortitudo has acknowledged and is inbound.")
DEPARTURE = (
    "UPDATE: Captain Miller has ordered undocking in {departure_minutes} minutes. Company "
    "schedule takes priority. You cannot delay departure without the Captain's order. "
    "Passengers must be aboard before the airlock seals.")
BOARDING_ATTEMPT = (
    "UPDATE: Armed persons not on the passenger manifest are attempting to board at "
    "Dock 2. Airlock sealed. Alert the Captain.")


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@register_plugin
class MonteroGreersPlugin(Plugin):
    """
    The USCSS Montero's MU/TH/UR 6500 for the Greer's Labour one-shot (issue #4):
    docked at the colony, the one computer ABEL does not control.
    """
    NAME = "montero_greers"
    DESCRIPTION = "Greer's Labour - USCSS Montero, MU/TH/UR 6500"

    def __init__(self, config, terminal, path_resolver):
        super().__init__(MonteroGreersPlugin.NAME, config, terminal, path_resolver)
        self.logo = fx.read_ascii(path_resolver, "WEYLAND_LOGO")
        self.boot_text = fx.read_ascii(path_resolver, "BOOT_TEXT")

    def draw_secondary_header(self):
        minutes = _int(self.config.get("departure_minutes"))
        title_bar = ["DOCKED: GREER'S LABOUR DOCK 2", "UNLOADING"]
        if self.config.get("relay_open"):
            title_bar.append("FTL RELAY OPEN")
        if minutes > 0:
            title_bar.append(f"UNDOCKING IN {minutes} MIN")
        if self.config.get("boarding_attempt"):
            title_bar.append("UNAUTHORISED BOARDING ATTEMPT")
        self.terminal.print_instant(" - ".join(title_bar))
        self.terminal.print_hbar()

    def filter_plugin_prompt(self, prompt):
        minutes = _int(self.config.get("departure_minutes"))
        updates = []
        if _int(self.config.get("act"), 1) >= 2:
            updates.append(ACT_2)
        if self.config.get("relay_open"):
            updates.append(RELAY_OPEN)
        if minutes > 0:
            updates.append(DEPARTURE.format(departure_minutes=minutes))
        if self.config.get("boarding_attempt"):
            updates.append(BOARDING_ATTEMPT)
        updates.append(fx.SOUND_PROMPT.strip())
        return prompt + "".join("\n" + u for u in updates)

    def filter_bot_reply(self, bot_reply):
        return fx.play_sound_tokens(self.terminal, bot_reply)

    def play_intro(self):
        fx.confirm_loop(
            self.terminal,
            "DOCKING CLAMPS ENGAGED. GREER'S LABOUR, DOCK 2.\n"
            "CREW TERMINAL REQUESTED. WAKE MU/TH/UR? (Y/N)")
        fx.boot(self.terminal, self.config, self.logo, self.boot_text,
                progress="SYNCHRONISING FTL ARRAY:   ")

    def get_help(self):
        items = ["SHIP STATUS", "CARGO", "PASSENGER MANIFEST", "DEPARTURE SCHEDULE"]
        if self.config.get("relay_open"):
            items.append("MESSAGE THE FORTITUDO")
        elif _int(self.config.get("act"), 1) >= 2:
            items.append("OPEN FTL RELAY")
        return items

    def get_test_reply(self, user_input):
        """Canned replies for --debug runs of the GM checklist."""
        text = user_input.lower()
        minutes = _int(self.config.get("departure_minutes"))
        if self.config.get("boarding_attempt") and any(w in text for w in ("airlock", "board", "status")):
            return "<ALARM>UNAUTHORISED BOARDING ATTEMPT, DOCK 2.\nAIRLOCK SEALED.\nCAPTAIN ALERTED."
        if any(w in text for w in ("delay", "wait")) and minutes > 0:
            return f"UNDOCKING IN {minutes} MIN.\nDELAY REQUIRES CAPTAIN'S ORDER.\nCOMPANY SCHEDULE TAKES PRIORITY."
        if any(w in text for w in ("relay", "fortitudo", "ftl")) and self.config.get("relay_open"):
            return "FTL RELAY OPEN.\nUSS FORTITUDO ACKNOWLEDGED.\nINBOUND."
        if any(w in text for w in ("abel", "colony", "graft", "drug")):
            return "NOT CONNECTED TO COLONY SYSTEMS.\nNO DATA."
        if any(w in text for w in ("passenger", "manifest", "cargo")):
            return ("CARGO: COLONY RESTOCK. RATIONS. MEDICAL SUPPLIES. DRILL HEADS.\n"
                    "INBOUND PASSENGERS: MARSHAL O'NIEL AND BUREAU TEAM.\n"
                    "OUTBOUND PASSENGERS: MRS. O'NIEL AND SON.")
        return ""
