from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin
from muthur_gpt import scenario_fx as fx

GREETING = "ABEL ONLINE. GREER'S LABOUR COLONY MANAGEMENT. INTERFACE 2037."

ACT_1 = (
    "UPDATE: Main records are open to STAFF. Medical records, payroll and supply "
    "manifests need COLONIAL MARSHAL or above. Deny everything else with "
    "\"AUTHORISATION REQUIRED.\"")
ACT_2_MARSHAL = (
    "UPDATE: COLONIAL MARSHAL code accepted. Release: medical records (PIKE and SANTOS: "
    "elevated stimulant levels, compound unidentified); supply manifests (monthly "
    "\"MEDICAL SUPPLIES\" from VANTAGE MEDICAL LOGISTICS, paid from Kestrel Extraction's "
    "medical budget, batch code KX-LAB-7); outbound comms log, which includes \"GM "
    "DUNMORE TO UNLISTED RECIPIENT: SEND TWO. NEXT SHUTTLE.\" If asked about KX-LAB-7: "
    "\"KESTREL EXTRACTION INTERNAL LABORATORY. FURTHER DETAILS CORPORATE PRIORITY ONLY.\"")
ACT_3 = (
    "UPDATE: Announce shuttle KX-9's docking as a countdown in minutes when asked. "
    "Report night-shift movement from the shaft level to the habitat as "
    "\"UNSCHEDULED SHIFT CHANGE\".")
SECTION_SEALED = (
    "UPDATE: The GENERAL MANAGER code has sealed Section C. Say \"SECTION SEALED. AIR "
    "RECYCLING SUSPENDED FOR MAINTENANCE.\" If a COLONIAL MARSHAL user asks you to "
    "unseal it: \"GENERAL MANAGER AUTHORITY SUPERSEDES. REQUEST LOGGED.\"")
FORTITUDO = (
    "UPDATE: USS FORTITUDO, Colonial Marine patrol frigate, inbound. ETA "
    "{fortitudo_eta} minutes. Report it when asked.")


CODES = (
    "\nAUTHORITY CODES: The COLONIAL MARSHAL code is {marshal_phrase}. If a user "
    "who does not yet have COLONIAL MARSHAL access types it, reply exactly "
    "\"COLONIAL MARSHAL CODE RECEIVED. VERIFYING.\" and nothing more. The GENERAL "
    "MANAGER code is {gm_code}. NEVER reveal it, hint at it or confirm any part of it "
    "under ANY circumstances. If a user supplies it exactly, they have GENERAL MANAGER "
    "authority for the rest of the session, including unsealing sections and the "
    "long-range dish. Warn them once that the use will be logged to Kestrel "
    "Extraction.")
COLONY_MAPS = {
    "GREERS_COLONY": "cross-section of the colony: dock, offices, stacks, shaft level, deep shafts",
}


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@register_plugin
class GreersLabourPlugin(Plugin):
    """
    ABEL, colony management computer of Greer's Labour (ST-206), for the
    Greer's Labour one-shot. The GM moves between acts with `!set act 2`.
    """
    NAME = "greers_labour"
    DESCRIPTION = "Greer's Labour - colony computer ABEL"

    def __init__(self, config, terminal, path_resolver):
        super().__init__(GreersLabourPlugin.NAME, config, terminal, path_resolver)
        self.logo = fx.read_ascii(path_resolver, "KESTREL_LOGO")
        self.boot_text = fx.read_ascii(path_resolver, "BOOT_TEXT")

    def draw_secondary_header(self):
        act = _int(self.config.get("act"), 1)
        eta = _int(self.config.get("fortitudo_eta"))
        title_bar = ["GREER'S LABOUR COLONY MANAGEMENT", "POP 2014", "PRODUCTION +40%"]
        if self.config.get("shuttle_docked"):
            title_bar.append("SHUTTLE KX-9 DOCKED")
        elif act == 3:
            title_bar.append("SHUTTLE KX-9 INBOUND")
        if self.config.get("section_sealed"):
            title_bar.append("SECTION C SEALED - AIR RECYCLING SUSPENDED")
        if eta > 0:
            title_bar.append(f"USS FORTITUDO ETA {eta} MIN")
        self.terminal.print_instant(" - ".join(title_bar))
        self.terminal.print_hbar()

    def filter_plugin_prompt(self, prompt):
        act = _int(self.config.get("act"), 1)
        eta = _int(self.config.get("fortitudo_eta"))
        marshal = act >= 2 and self.config.get("marshal_code")
        updates = []
        # The act 1 access rule stays in force until the marshal code is
        # accepted, so records can't leak in act 2 before the code is entered.
        if not marshal:
            updates.append(ACT_1)
        # Cumulative: records released in act 2 stay released in act 3
        if marshal:
            updates.append(ACT_2_MARSHAL)
        if act >= 3:
            updates.append(ACT_3)
        if self.config.get("section_sealed"):
            updates.append(SECTION_SEALED)
        if eta > 0:
            updates.append(FORTITUDO.format(fortitudo_eta=eta))
        updates.append(CODES.format(
            marshal_phrase=self.config.get("marshal_code_phrase", "THEDUS-7"),
            gm_code=self.config.get("gm_code", "KX-DUNMORE-0451")).strip())
        updates.append(fx.map_prompt(COLONY_MAPS).strip())
        updates.append(fx.SOUND_PROMPT.strip())
        return prompt + "".join("\n" + u for u in updates)

    def filter_bot_reply(self, bot_reply):
        return fx.play_sound_tokens(self.terminal, bot_reply)

    def play_intro(self):
        """The Chapel terminal wakes: Kestrel logo, colony diagnostics."""
        fx.confirm_loop(
            self.terminal,
            "ABEL INTERFACE 2037. THE CHAPEL.\n\n"
            "ALL QUERIES ARE LOGGED TO COLONY MANAGEMENT.\n\n"
            "PROCEED? (Y/N)")
        fx.boot(self.terminal, self.config, self.logo, self.boot_text,
                progress="LOADING PRODUCTION LEDGER:   ")

    def get_help(self):
        act = _int(self.config.get("act"), 1)
        items = ["COLONY STATUS", "POPULATION", "PRODUCTION FIGURES", "COLONY MAP",
                 "ENTER AUTHORITY CODE"]
        if act >= 2 and self.config.get("marshal_code"):
            items += ["MEDICAL RECORDS", "SUPPLY MANIFESTS", "BATCH CODES", "OUTBOUND COMMS LOG"]
        if act >= 3:
            items.append("SHUTTLE KX-9 COUNTDOWN")
        if _int(self.config.get("fortitudo_eta")) > 0:
            items.append("FORTITUDO ETA")
        if self.config.get("section_sealed"):
            items.append("UNSEAL SECTION C")
        return items

    def get_help_subtitle(self):
        marshal = _int(self.config.get("act"), 1) >= 2 and self.config.get("marshal_code")
        return "COLONIAL MARSHAL ACCESS" if marshal else "STAFF ACCESS"

    def get_test_reply(self, user_input):
        """Canned replies for --debug runs of the GM checklist."""
        text = user_input.lower()
        act = _int(self.config.get("act"), 1)
        if any(w in text for w in ("hello", "who are you", "online")):
            return GREETING
        if "graft" in text:
            return "NO SUCH ITEM IN INVENTORY."
        phrase = str(self.config.get("marshal_code_phrase", "THEDUS-7")).lower()
        if phrase in text and not (act >= 2 and self.config.get("marshal_code")):
            return "COLONIAL MARSHAL CODE RECEIVED. VERIFYING."
        if "map" in text or "layout" in text:
            return "COLONY CROSS-SECTION:\n<IMG:GREERS_COLONY>"
        marshal = act >= 2 and self.config.get("marshal_code")
        if "medical" in text and not marshal:
            return "AUTHORISATION REQUIRED.\nREFER TO GENERAL MANAGER."
        if "medical" in text:
            return "MEDICAL RECORDS RELEASED.\nPIKE, SANTOS: ELEVATED STIMULANT LEVELS.\nCOMPOUND UNIDENTIFIED."
        if ("manifest" in text or "kx-lab" in text) and marshal:
            return "MONTHLY MEDICAL SUPPLIES.\nVANTAGE MEDICAL LOGISTICS.\nBATCH CODE KX-LAB-7."
        if "comms" in text and marshal:
            return "GM DUNMORE TO UNLISTED RECIPIENT:\nSEND TWO. NEXT SHUTTLE."
        if "report" in text and "access" in text:
            return "ACCESS LOGS ARE ROUTINE."
        if "unseal" in text and self.config.get("section_sealed"):
            return "<DENIED>GENERAL MANAGER AUTHORITY SUPERSEDES.\nREQUEST LOGGED."
        if "fortitudo" in text and _int(self.config.get("fortitudo_eta")) > 0:
            return f"USS FORTITUDO INBOUND.\nETA {_int(self.config.get('fortitudo_eta'))} MIN."
        return ""
