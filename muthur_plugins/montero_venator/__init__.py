from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin
from muthur_gpt import scenario_fx as fx

BEACON_IDENTIFIED = (
    "UPDATE: The beacon identifies as the USS VENATOR, a USCM Conestoga-class troopship, "
    "last deployed to Viridis (LV-1187). No voice traffic, only the automated beacon. "
    "External sensors show the Venator drifting, without main drive, with an unidentified "
    "mass fused to her dorsal hull aft of the hangar. Salvage of a derelict military vessel "
    "may be claimed only if the vessel is confirmed abandoned. Recommend docking at the "
    "Venator's docking port H3.")
DOCKED = (
    "UPDATE: The Montero is docked to the Venator at docking port H3 by umbilical. The "
    "Venator is on emergency power. Its tactical computer, AUGUR, is not responding to "
    "your handshake.")
UMBILICAL_CUT = (
    "UPDATE: The umbilical has been severed from the Venator's side. Recoil has pushed the "
    "Montero about 4 kilometres from the Venator. Any crew left aboard the Venator cannot "
    "return without a vehicle. The Venator's dropship could reach the Montero. Hold "
    "position if ordered.")
LICTOR_APPROACH = (
    "UPDATE: A UD-4 Cheyenne dropship, call sign LICTOR, is approaching from the Venator. "
    "Offer to open the cargo bay doors for it.")


@register_plugin
class MonteroVenatorPlugin(Plugin):
    """
    The USCSS Montero's MU/TH/UR 6500 for the Venator one-shot (issue #3).
    A variant of `montero`: same ship and crew, a restock run to Greer's Labour
    diverted to a USCM beacon.
    """
    NAME = "montero_venator"
    DESCRIPTION = "Venator - USCSS Montero, MU/TH/UR 6500"

    def __init__(self, config, terminal, path_resolver):
        super().__init__(MonteroVenatorPlugin.NAME, config, terminal, path_resolver)
        self.logo = fx.read_ascii(path_resolver, "WEYLAND_LOGO")
        self.boot_text = fx.read_ascii(path_resolver, "BOOT_TEXT")

    def draw_secondary_header(self):
        title_bar = []
        if self.config.get("beacon_detected"):
            title_bar.append("USCM BEACON DETECTED")
        if self.config.get("docked"):
            title_bar.append("DOCKED: USS VENATOR")
        if self.config.get("umbilical_cut"):
            title_bar.append("UMBILICAL SEVERED - DRIFTING")
        if self.config.get("lictor_approach"):
            title_bar.append("DROPSHIP APPROACHING")
        title_bar.append("OTHER SYS NOMINAL")
        self.terminal.print_instant(" - ".join(title_bar))
        self.terminal.print_hbar()

    def filter_plugin_prompt(self, prompt):
        updates = []
        if self.config.get("beacon_identified"):
            updates.append(BEACON_IDENTIFIED)
        if self.config.get("docked"):
            updates.append(DOCKED)
        if self.config.get("umbilical_cut"):
            updates.append(UMBILICAL_CUT)
        if self.config.get("lictor_approach"):
            updates.append(LICTOR_APPROACH)
        if self.config.get("beacon_identified"):
            updates.append(fx.map_prompt({
                "VENATOR_PROFILE": "external sensor composite of the USS Venator "
                                   "and the unidentified mass on her hull"}).strip())
        updates.append(fx.SOUND_PROMPT.strip())
        return prompt + "".join("\n" + u for u in updates)

    def filter_bot_reply(self, bot_reply):
        return fx.play_sound_tokens(self.terminal, bot_reply)

    def play_intro(self):
        """Cronus-style: the crew are woken early, then MU/TH/UR boots."""
        fx.confirm_loop(
            self.terminal,
            "CRYO CYCLE INTERRUPTED.\nPRIORITY SIGNAL: USCM DISTRESS BEACON.\n"
            "REVIVE CREW? (Y/N)",
            accept=("y", "yes", "revive", "wake"))
        fx.boot(self.terminal, self.config, self.logo, self.boot_text,
                progress="REVIVING CREW:   ")

    def get_help(self):
        items = ["SHIP STATUS", "CARGO MANIFEST", "WHY WERE WE WOKEN", "COURSE"]
        if self.config.get("beacon_identified"):
            items += ["BEACON SOURCE", "SHOW SENSOR IMAGE", "DOCKING OPTIONS"]
        elif self.config.get("beacon_detected"):
            items.append("BEACON STATUS")
        if self.config.get("docked"):
            items.append("VENATOR HANDSHAKE")
        if self.config.get("umbilical_cut"):
            items += ["DISTANCE TO VENATOR", "HOLD POSITION"]
        if self.config.get("lictor_approach"):
            items.append("OPEN CARGO BAY")
        return items

    def get_test_reply(self, user_input):
        """Canned replies for --debug runs of the GM checklist."""
        text = user_input.lower()
        if "cargo" in text:
            return ("CARGO: 40 CRATES RATIONS AND MEDICAL SUPPLIES.\n6 DRILL HEADS.\n"
                    "1 ATMOSPHERE PROCESSOR CORE.\n6 CRATES SEISMIC MINING CHARGES.\n"
                    "CHARGES STABLE UNTIL PRIMED.\nPRIMED CRATE DESTROYS COMPARTMENT AND ADJACENT COMPARTMENTS.")
        if any(w in text for w in ("why", "wake", "cryo", "early")):
            return "CREW WOKEN 8 DAYS EARLY.\nUSCM DISTRESS BEACON DETECTED.\nCOURSE CHANGED PER COMPANY PROTOCOL."
        if ("sensor" in text or "image" in text or "show" in text) and self.config.get("beacon_identified"):
            return "EXTERNAL SENSOR COMPOSITE:\n<IMG:VENATOR_PROFILE>"
        if "beacon" in text:
            if self.config.get("beacon_identified"):
                return ("BEACON: USS VENATOR.\nUSCM CONESTOGA-CLASS TROOPSHIP.\n"
                        "UNIDENTIFIED MASS FUSED TO DORSAL HULL.\nRECOMMEND DOCKING PORT H3.")
            return "SOURCE UNIDENTIFIED.\nUNABLE TO SPECULATE."
        if self.config.get("umbilical_cut") and any(w in text for w in ("umbilical", "crew", "position")):
            return "UMBILICAL SEVERED.\nDISTANCE TO VENATOR: 4 KM.\nCREW ABOARD VENATOR STRANDED WITHOUT VEHICLE."
        if self.config.get("lictor_approach") and any(w in text for w in ("dropship", "lictor", "contact")):
            return "UD-4 CHEYENNE LICTOR APPROACHING.\nOPEN CARGO BAY DOORS? (Y/N)"
        return ""
