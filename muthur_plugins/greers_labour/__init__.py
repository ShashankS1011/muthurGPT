from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin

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

    def __init__(self, config, terminal, path_resolver):
        super().__init__(GreersLabourPlugin.NAME, config, terminal, path_resolver)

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
        updates = []
        if act == 1:
            updates.append(ACT_1)
        if act == 2 and self.config.get("marshal_code"):
            updates.append(ACT_2_MARSHAL)
        if act == 3:
            updates.append(ACT_3)
        if self.config.get("section_sealed"):
            updates.append(SECTION_SEALED)
        if eta > 0:
            updates.append(FORTITUDO.format(fortitudo_eta=eta))
        return prompt + "".join("\n" + u for u in updates)

    def get_test_reply(self, user_input):
        """Canned replies for --debug runs of the GM checklist."""
        text = user_input.lower()
        act = _int(self.config.get("act"), 1)
        if any(w in text for w in ("hello", "who are you", "online")):
            return GREETING
        if "graft" in text:
            return "NO SUCH ITEM IN INVENTORY."
        if "medical" in text and not (act >= 2 and self.config.get("marshal_code")):
            return "AUTHORISATION REQUIRED.\nREFER TO GENERAL MANAGER."
        if "report" in text and "access" in text:
            return "ACCESS LOGS ARE ROUTINE."
        if "unseal" in text and self.config.get("section_sealed"):
            return "GENERAL MANAGER AUTHORITY SUPERSEDES.\nREQUEST LOGGED."
        if "fortitudo" in text and _int(self.config.get("fortitudo_eta")) > 0:
            return f"USS FORTITUDO INBOUND.\nETA {_int(self.config.get('fortitudo_eta'))} MIN."
        return ""
