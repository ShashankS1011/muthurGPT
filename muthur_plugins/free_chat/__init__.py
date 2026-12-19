from muthur_gpt.plugin_base import register_plugin
from muthur_gpt.plugin_base import Plugin


@register_plugin
class FreeChatPlugin(Plugin):
    """
    Free chat: a generic MU/TH/UR terminal with no adventure loaded.
    """
    NAME = "free_chat"
    DESCRIPTION = "Free chat - no scenario loaded"

    def __init__(self, config, terminal, path_resolver):
        super().__init__(FreeChatPlugin.NAME, config, terminal, path_resolver)

    def draw_secondary_header(self):
        self.terminal.print_instant("OPEN TERMINAL - NO SCENARIO LOADED")
        self.terminal.print_hbar()

    def get_help(self):
        return ["SHIP STATUS", "SYSTEMS QUERIES", "GENERAL RECORDS"]

    def get_test_reply(self, user_input):
        if "what can you do" in user_input.lower():
            return "SHIP STATUS.\nSYSTEMS QUERIES.\nGENERAL RECORDS.\nENTER QUERY."
        return ""
