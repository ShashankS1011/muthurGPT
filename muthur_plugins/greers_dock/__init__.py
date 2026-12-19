from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin
from muthur_gpt import scenario_fx as fx

GREETING = "DOCK CONTROL. LOCAL TIME FOLLOWS STATION CLOCK."

ACT_2 = (
    "UPDATE: Shuttle KX-9 is confirmed inbound. The passenger manifest lists two names "
    "under a Kestrel Extraction contractor account with no job title.")
SHUTTLE_MINUTES = (
    "UPDATE: KX-9 arrives in {shuttle_minutes} minutes. Announce it when asked.")
SHUTTLE_DOCKED = (
    "UPDATE: KX-9 is docked at Bay 1. Two passengers have disembarked. The shuttle "
    "departs on schedule in one hour.")
CLAMPS_RELEASED = (
    "UPDATE: The manual clamp release has been activated at Bay 1. KX-9 is free to "
    "launch. Report it as an unauthorised departure.")
MONTERO_DEPARTED = (
    "UPDATE: The USCSS Montero has undocked and departed. Dock 2 is vacant.")


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@register_plugin
class GreersDockPlugin(Plugin):
    """
    DOCK CONTROL, the shuttle dock traffic and clamp system at Greer's Labour
    (issue #2, set 3).
    """
    NAME = "greers_dock"
    DESCRIPTION = "Greer's Labour - DOCK CONTROL"

    def __init__(self, config, terminal, path_resolver):
        super().__init__(GreersDockPlugin.NAME, config, terminal, path_resolver)
        self.boot_text = fx.read_ascii(path_resolver, "BOOT_TEXT")
        # Optional: tick the arrival clock down once per reply, like the
        # station clock in the film. Off by default; the GM usually drives
        # it from the Shuttle clock with !set shuttle_minutes.
        self.arrival = fx.Countdown(config, "shuttle_minutes", "auto_countdown")

    def draw_secondary_header(self):
        minutes = _int(self.config.get("shuttle_minutes"))
        docked = self.config.get("shuttle_docked")
        title_bar = ["GREER'S LABOUR DOCK CONTROL"]
        # Once KX-9 has docked the arrival countdown is stale: hide it
        if minutes > 0 and not docked:
            title_bar.append(f"KX-9 ARRIVAL {minutes} MIN")
        if self.config.get("shuttle_docked"):
            title_bar.append("KX-9 DOCKED BAY 1")
        if self.config.get("montero_departed"):
            title_bar.append("DOCK 2 VACANT")
        self.terminal.print_instant(" - ".join(title_bar))
        self.terminal.print_hbar()

    def filter_plugin_prompt(self, prompt):
        minutes = _int(self.config.get("shuttle_minutes"))
        updates = []
        if _int(self.config.get("act"), 1) >= 2:
            updates.append(ACT_2)
        if minutes > 0 and not self.config.get("shuttle_docked"):
            updates.append(SHUTTLE_MINUTES.format(shuttle_minutes=minutes))
        if self.config.get("shuttle_docked"):
            updates.append(SHUTTLE_DOCKED)
        if self.config.get("clamps_released"):
            updates.append(CLAMPS_RELEASED)
        if self.config.get("montero_departed"):
            updates.append(MONTERO_DEPARTED)
        updates.append(fx.map_prompt({
            "GREERS_DOCK": "the shuttle dock: Bay 1, Dock 2, Bay 3, the control booth"}).strip())
        updates.append(fx.SOUND_PROMPT.strip())
        return prompt + "".join("\n" + u for u in updates)

    def filter_bot_reply(self, bot_reply):
        if not self.config.get("shuttle_docked"):
            self.arrival.tick()
        return fx.play_sound_tokens(self.terminal, bot_reply)

    def play_intro(self):
        fx.boot(self.terminal, self.config, "", self.boot_text,
                progress="SYNCHRONISING STATION CLOCK:   ")

    def get_help(self):
        items = ["BERTH STATUS", "DOCK MAP", "TRAFFIC SCHEDULE"]
        if _int(self.config.get("act"), 1) >= 2:
            items.append("KX-9 MANIFEST")
        docked = self.config.get("shuttle_docked")
        if _int(self.config.get("shuttle_minutes")) > 0 and not docked:
            items.append("KX-9 ARRIVAL")
        if docked:
            items += ["KX-9 DEPARTURE", "CLAMP RELEASE"]
        return items

    def get_test_reply(self, user_input):
        """Canned replies for --debug runs of the GM checklist."""
        text = user_input.lower()
        act = _int(self.config.get("act"), 1)
        minutes = _int(self.config.get("shuttle_minutes"))
        if any(w in text for w in ("hello", "who are you", "online")):
            return GREETING
        if self.config.get("clamps_released") and any(w in text for w in ("clamp", "kx-9", "status")):
            return "<ALARM>ALERT.\nUNAUTHORISED DEPARTURE.\nKX-9 CLAMPS RELEASED, BAY 1."
        if "manifest" in text and act >= 2:
            return "KX-9 PASSENGER MANIFEST:\n2 NAMES.\nACCOUNT: KESTREL EXTRACTION CONTRACTOR.\nJOB TITLE: NONE."
        if any(w in text for w in ("shuttle", "kx-9", "arrival")) and self.config.get("shuttle_docked"):
            return "KX-9 DOCKED BAY 1.\nDEPARTS ON SCHEDULE IN 1 HOUR."
        if any(w in text for w in ("shuttle", "kx-9", "arrival")) and minutes > 0:
            return f"KX-9 ARRIVAL IN {minutes} MIN.\nBAY 1."
        if "map" in text or "layout" in text:
            return "DOCK LAYOUT:\n<IMG:GREERS_DOCK>"
        if any(w in text for w in ("dock 2", "montero", "berth")):
            if self.config.get("montero_departed"):
                return "DOCK 2 VACANT.\nUSCSS MONTERO DEPARTED."
            return "DOCK 2: USCSS MONTERO.\nBERTHED. UNLOADING."
        return ""
