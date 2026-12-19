from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin

GREETING = "BUREAU LINK. ST-206 OFFICE. MARSHAL C. O'NIEL COMMANDING."

ACT_2 = (
    "UPDATE: Open case: deaths of PIKE and SANTOS. Evidence chain is available for "
    "logging. If asked, note that Pruitt's safe contains a ledger not entered into "
    "evidence.")
EVIDENCE_LOGGED = (
    "UPDATE: Evidence sealed under Bureau authority: blood work, Graft packets with "
    "batch code KX-LAB-7, Pruitt's ledger, a copy of GM Dunmore's outbound message. "
    "Copies held locally. Only a Bureau officer or the forensic unit Hollis can "
    "retrieve them.")
ABEL_LINK_CUT = (
    "UPDATE: The colony link to ABEL is down. You have local records only. You cannot "
    "open doors or reach the long-range dish.")


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@register_plugin
class GreersMarshalPlugin(Plugin):
    """
    BUREAU LINK, the Colonial Marshal Bureau terminal in the marshal's office at
    Greer's Labour (issue #2, set 2).
    """
    NAME = "greers_marshal"

    def __init__(self, config, terminal, path_resolver):
        super().__init__(GreersMarshalPlugin.NAME, config, terminal, path_resolver)

    def draw_secondary_header(self):
        title_bar = ["COLONIAL MARSHAL BUREAU - ST-206 OFFICE"]
        if self.config.get("evidence_logged"):
            title_bar.append("EVIDENCE SEALED")
        if self.config.get("abel_link_cut"):
            title_bar.append("COLONY LINK DOWN - LOCAL ONLY")
        self.terminal.print_instant(" - ".join(title_bar))
        self.terminal.print_hbar()

    def filter_plugin_prompt(self, prompt):
        updates = []
        if _int(self.config.get("act"), 1) >= 2:
            updates.append(ACT_2)
        if self.config.get("evidence_logged"):
            updates.append(EVIDENCE_LOGGED)
        if self.config.get("abel_link_cut"):
            updates.append(ABEL_LINK_CUT)
        return prompt + "".join("\n" + u for u in updates)

    def get_test_reply(self, user_input):
        """Canned replies for --debug runs of the GM checklist."""
        text = user_input.lower()
        if any(w in text for w in ("hello", "who are you", "online")):
            return GREETING
        if "general manager" in text or "dunmore" in text:
            return "REQUEST DENIED.\nBUREAU RECORDS NOT RELEASED TO COLONY MANAGEMENT."
        if "roster" in text:
            return ("DUTY ROSTER:\nMARSHAL O'NIEL\nDEPUTY MARSHAL CALDER\nDEPUTY MARSHAL BANERJEE\n"
                    "DR. VOS\nOKONKWO-REYES\nFORENSIC UNIT HOLLIS\n"
                    "RESIDENT DEPUTIES: BALLARD, MONTAGUE, SAARINEN, ODUYA, BRODY.")
        if "evidence" in text and self.config.get("evidence_logged"):
            return ("EVIDENCE SEALED:\nBLOOD WORK\nGRAFT PACKETS, BATCH KX-LAB-7\n"
                    "PRUITT LEDGER\nCOPY: GM DUNMORE OUTBOUND MESSAGE.")
        if any(w in text for w in ("door", "dish")) and self.config.get("abel_link_cut"):
            return "COLONY LINK DOWN.\nLOCAL RECORDS ONLY.\nUNABLE TO COMPLY."
        return ""
