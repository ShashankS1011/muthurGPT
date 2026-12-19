import json
import os.path
import sys
from datetime import datetime

from muthur_gpt import app_config
from muthur_gpt import bots
from muthur_gpt import constants
from muthur_gpt import launcher
from muthur_gpt import llm_settings
from muthur_gpt import muthur_terminal
from muthur_gpt import path_utils
from muthur_gpt import plugin_base


class MuthurController():
    """
    Controls main MU/TH/UR cycle
    """
    def __init__(self, config, path_resolver, terminal, plugin, bot,
                 args=None, settings=None):
        self.config = config
        self.args = args
        self.settings = settings  # provider settings resolved at startup
        self.path_resolver = path_resolver
        self.terminal = terminal
        self.plugin = plugin
        self.bot = bot
        self.plugin_name = plugin.get_name()
        self._uplink_hint_shown = False
        self._help_items = []  # the last help screen, for number choices

    def run(self):
        user_input = ''
        try:
            # Play intro. Inside the try: boot menus read input too, so
            # Ctrl-D / Ctrl-C there must end the session cleanly as well.
            self.terminal.clear()
            if not self.config.get(constants.CONFIG_KEY_SKIP_INTRO):
                self.plugin.play_intro()

            # Loop to interactively ask questions from the terminal
            while True:
                self.terminal.clear()
                if user_input.startswith("!"):
                    self.terminal.print_header("Admin panel")
                    self.handle_command(user_input)
                else:
                    self.terminal.print_header()
                    self.plugin.draw_secondary_header()  # [plugin only, optional]
                    # A number right after the help screen means that query
                    user_input = self.resolve_help_choice(user_input)
                    self.terminal.print_previous_input(user_input)
                    help_reply = self.help_reply(user_input)
                    if help_reply:
                        # Answered locally: no model call, same every time
                        bot_reply = help_reply
                    elif user_input:
                        # Filter input before sending to bot [plugin only, optional]
                        user_input = self.plugin.filter_user_input(user_input)
                        bot_reply = self.get_bot_reply(user_input)
                    else:
                        # This is either the first message or there is no user input.
                        bot_reply = self.config.get(constants.CONFIG_KEY_GENERIC_BOT_MESSAGE)

                    if not help_reply:
                        # Filter bot reply [plugin only, optional]
                        bot_reply = self.plugin.filter_bot_reply(bot_reply)

                    # Display reply
                    self.terminal.print_reply(bot_reply)

                # Prompt user for input
                user_input = self.terminal.get_input()
        except (KeyboardInterrupt, EOFError):
            print("\nSession ended.")
            self.config.save(name=f'{self.plugin.get_name()}_{datetime.now().strftime("%Y-%m-%d-%H-%M")}')
            print()

    def resolve_help_choice(self, user_input):
        """
        Map a number to a query from the help screen shown just before.
        Numbers only count straight after help, so a typed "3" elsewhere
        (a code, a count) still goes to the terminal unchanged.
        """
        items, self._help_items = self._help_items, []
        choice = user_input.strip()
        if items and choice.isdigit() and 1 <= int(choice) <= len(items):
            return items[int(choice) - 1]
        return user_input

    def help_reply(self, user_input):
        """The help screen, if `user_input` asks for it and the plugin has one."""
        if user_input.strip().lower() not in constants.HELP_WORDS:
            return ""
        items = self.plugin.get_help()
        if not items:
            return ""
        self._help_items = list(items)
        return self.plugin.help_screen(items)

    def get_bot_reply(self, user_input):
        """
        Ask the bot, turning provider failures into an in-universe line
        so the session carries on.
        """
        try:
            return self.bot.get_reply(user_input)
        except bots.ProviderError as e:
            if self.settings is not None and self.settings.debug_errors:
                print(f"[{self.settings.provider}] {e}", file=sys.stderr)
            elif self.settings is not None and not e.refused and not self._uplink_hint_shown:
                # Say why once, so "SIGNAL LOST" is never a mystery
                self._uplink_hint_shown = True
                reason = str(e).strip().splitlines()[0][:160] if str(e).strip() else type(e).__name__
                s = self.settings
                print(f"[uplink {s.provider} {s.model}] {reason}\n"
                      f"[fix: {launcher.fix_hint(s.provider, s.model, s.base_url or '')}]\n"
                      "[or restart with --provider; --debug-errors shows every error]",
                      file=sys.stderr)
            if e.refused:
                return constants.ERROR_LINE_REFUSED
            return constants.ERROR_LINE_UPLINK

    def handle_command(self, command: str):
        if command.startswith("!exit"):
            print("Exiting MU/TH/UR....")  # implement saves!
            sys.exit()
        elif command.startswith("!print"):
            parts = command.split()
            if len(parts) == 1:
                print("Printing the configuration")
                print(json.dumps(self.config.config, indent=4))
            elif len(parts) == 2:
                key = parts[1].replace('"', "").replace("'", "")
                value = self.config.get(key, None)
                if value is not None:
                    print(f"{key}: {value}")
                else:
                    print(f"Key '{key}' not found in configuration.")
        elif command.startswith("!set"):
            parts = command.split()
            if len(parts) == 3:
                self.config.set(parts[1], parts[2])
                try:
                    self.reload_bot()
                except Exception as e:
                    print(f"Failed to reload plugin: {e}")
            elif len(parts) == 4:
                self.config.set(parts[1], parts[2], parts[3])
                try:
                    self.reload_bot()
                except Exception as e:
                    print(f"Failed to reload plugin: {e}")
            else:
                print(f"Invalid command")
        elif command.startswith("!save"):
            parts = command.split()
            if len(parts) == 1:
                self.config.save()
            if len(parts) == 2:
                name = parts[1]
                self.config.save(name)
        else:
            print(f"Command {command} not implemented")

    def reload_bot(self):
        """
        Rebuild the bot after a config change, keeping the provider, model and
        credentials chosen at startup. Conversation history is kept.
        """
        print('Attempting to reload chatbot')
        history = getattr(self.bot, "history", [])
        debug = self.config.get(constants.CONFIG_KEY_DEBUG) or \
            getattr(self.args, "debug", False)
        if not debug and self.settings is None:
            # Started in debug mode and debug was switched off with !set
            self.settings = llm_settings.resolve(self.args, self.config)
        if debug:
            print('Reloading test bot')
            self.bot = bots.TestBot(self.plugin)
        else:
            print(f'Reloading {self.settings.provider} bot ({self.settings.model})')
            self.bot = bots.create_provider_bot(self.plugin.build_prompt(), self.settings)
        self.bot.history = list(history)
        print('ChatBot reloaded successfully')

    @staticmethod
    def create_from_args(args):
        interactive = launcher.is_interactive() and not getattr(args, "no_menu", False)
        if not args.save_file:
            args.plugin_name = launcher.resolve_plugin(
                getattr(args, "plugin_name", None), interactive)
        config = {}
        if args.save_file:
            muthur_lib = os.path.normpath(os.path.join(os.path.dirname(__file__), '..'))
            save_file_path = os.path.join(muthur_lib, constants.SAVES_DIR, args.save_file + constants.SAVE_EXT)
            if not os.path.exists(save_file_path):
                raise FileNotFoundError(f"Savefile {args.save_file}{constants.SAVE_EXT} not found")
            else:
                print(f"Loading save file {args.save_file} ....")
                """
                Loading savefile data
                """
                with open(save_file_path, "r") as file:
                    save_file_data = json.load(file)
                args.plugin_name = save_file_data['plugin']
                config = app_config.Config(args.plugin_name, save_file_data['saved_config'])

        path_resolver = path_utils.PathResolver(args.plugin_name)  # regardless of savefile
        if not args.save_file:
            config = app_config.Config(args.plugin_name)
        terminal = muthur_terminal.MuthurTerminal(config, path_resolver, args.mute)
        try:
            plugin = plugin_base.Plugin.create_plugin(
                args.plugin_name, config, terminal, path_resolver)  # regardless of savefile
        except plugin_base.UnknownPluginError as e:
            # e.g. a save file naming a plugin that has since been removed
            print(f"muthur: {e}", file=sys.stderr)
            sys.exit(2)
        settings = None
        debug = getattr(args, "debug", False) or config.get(constants.CONFIG_KEY_DEBUG)
        try:
            if not debug and not getattr(args, "no_check", False):
                if interactive and not launcher.provider_was_chosen(args):
                    args.provider = launcher.choose_provider(args, config)
                else:
                    launcher.warn_if_unavailable(args, config, interactive)
            if not debug:
                settings = llm_settings.resolve(args, config)
            bot = bots.ChatBot.create_bot(args, config, plugin, settings)
        except llm_settings.SettingsError as e:
            print(f"muthur: {e}", file=sys.stderr)
            sys.exit(2)
        return MuthurController(
            config, path_resolver, terminal, plugin, bot, args=args, settings=settings)
