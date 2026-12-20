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
                    if self.handle_command(user_input):
                        return  # !exit: signed off and auto-saved
                else:
                    self.terminal.print_header()
                    self.plugin.draw_secondary_header()  # [plugin only, optional]
                    # A number right after the help screen means that query
                    user_input = self.resolve_help_choice(user_input)
                    self.terminal.print_previous_input(user_input)
                    if self.is_exit_phrase(user_input):
                        # Plain-words exit, answered locally: no model call
                        if self.confirm_exit():
                            return  # signed off and auto-saved
                        # Refused, or not confirmed: back to the prompt
                        user_input = self.terminal.get_input()
                        continue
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
            self.auto_save()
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

    @staticmethod
    def _normalise_phrase(text):
        """Case/space/trailing-punctuation-insensitive form of a phrase."""
        return " ".join(str(text).strip().lower().split()).rstrip(".!")

    def exit_words(self):
        """
        The plain-words exit phrases: "exit_words" from config.json, or the
        defaults when it is missing or not a list of phrases. An empty list
        turns plain-words exit off; a single string is one phrase.
        """
        configured = self.config.get(constants.CONFIG_KEY_EXIT_WORDS, None)
        if configured is None:
            configured = constants.DEFAULT_EXIT_WORDS
        elif isinstance(configured, str):
            configured = [configured]
        elif not isinstance(configured, (list, tuple)):
            configured = constants.DEFAULT_EXIT_WORDS
        return {self._normalise_phrase(word) for word in configured
                if isinstance(word, str) and self._normalise_phrase(word)}

    def is_exit_phrase(self, user_input):
        """True if `user_input` is exactly an exit phrase (never a query
        that merely contains one, so "quit the reactor" reaches the model)."""
        return self._normalise_phrase(user_input) in self.exit_words()

    def confirm_exit(self):
        """
        Ask before ending on a plain-words exit, so a stray "quit"
        mid-scene does not end the game. A plugin may refuse outright
        (see Plugin.get_exit_refusal). Returns True only when the session
        has ended: "Y" signs off and auto-saves, anything else (and a
        refusal) returns to the prompt. No model call either way.
        """
        refusal = ""
        get_refusal = getattr(self.plugin, "get_exit_refusal", None)
        if callable(get_refusal):
            refusal = get_refusal() or ""
        if refusal:
            self.terminal.print_reply(str(refusal))
            return False
        self.terminal.print_reply(constants.EXIT_CONFIRM_PROMPT)
        if self.terminal.get_input().strip().lower() != "y":
            return False
        self.end_session()
        return True

    def auto_save(self):
        """The usual auto-save, named as Ctrl-C / Ctrl-D have always named it."""
        self.config.save(
            name=f'{self.plugin.get_name()}_{datetime.now().strftime("%Y-%m-%d-%H-%M")}')

    def end_session(self):
        """In-character sign-off, then the usual auto-save."""
        if self.terminal is not None:
            self.terminal.print_reply(constants.EXIT_SIGN_OFF)
        else:
            print(constants.EXIT_SIGN_OFF)
        self.auto_save()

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
        """Run an admin command. Returns True when the session should end."""
        if command.startswith("!exit"):
            # The GM's exit: no confirmation and no plugin refusal, but it
            # signs off and auto-saves like every other way out.
            self.end_session()
            return True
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
