"""
Shared screen and sound effects for the ALIEN RPG one-shot scenario plugins
(venator, montero_venator, montero_greers, greers_labour, greers_marshal,
greers_dock).

They follow the patterns of the bundled cronus and fort_nebraska plugins:
a boot sequence with a logo, slow boot text and a progress bar; sound cues
triggered by tokens in the bot's reply; ASCII schematics shown with
<IMG:NAME> tokens; and countdowns drawn in the secondary header.
"""

READY_TEXT = "INTERFACE READY FOR INQUIRY.\nTERMINAL ACCESS GRANTED."

# Reply tokens the prompts may emit. Each is removed from the reply and
# plays its sounds in order.
SOUND_TOKENS = {
    "<ALARM>": ["horn", "horn", "horn"],
    "<PRINT>": ["printer1"],
    "<DENIED>": ["rattle"],
}

SOUND_PROMPT = (
    "\nSOUND CUES: Start a reply with <ALARM> when you announce an emergency, "
    "alarm, breach, countdown or lockdown. Start a reply with <PRINT> when you "
    "print or transmit a document. Start a reply with <DENIED> when you refuse "
    "access. Use at most one cue per reply and never explain them.")


def map_prompt(maps):
    """
    Prompt text that lets the bot show ASCII schematics, as the cronus
    plugin does. `maps` maps an image name to a description.
    """
    lines = "\n".join(f"- <IMG:{name}>: {desc}" for name, desc in maps.items())
    return (
        "\nSCHEMATICS: You can display these schematics by putting the token in "
        "your reply. They are replaced automatically with the image. Always ask "
        "the user to confirm before displaying one, show only one per reply, "
        "and put any caption above the token.\n" + lines)


def read_ascii(path_resolver, name):
    """Read an ASCII art resource, or return an empty string if missing."""
    path = path_resolver.get_ascii_path(name)
    if not path:
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def play_sound_tokens(terminal, reply, tokens=None):
    """Strip sound tokens from a reply and play their sounds."""
    tokens = tokens or SOUND_TOKENS
    for token, sounds in tokens.items():
        if token in reply:
            reply = reply.replace(token, "")
            for sound in sounds:
                terminal.play_sound(sound)
                terminal.wait(0.6)
    return reply.lstrip()


def confirm_loop(terminal, question, accept=("y", "yes")):
    """Repeat a question until the user accepts, buzzing on anything else."""
    while True:
        terminal.print_instant(question)
        answer = input("\n»  ").strip().lower()
        terminal.clear()
        if answer in accept:
            return
        terminal.play_sound("rattle")


def boot(terminal, config, logo, boot_text, progress=None, ready=READY_TEXT):
    """The cronus-style boot: noise, logo, slow boot text, progress bar."""
    terminal.wait(1)
    terminal.play_sound("beep")
    terminal.print_noise_screen(2)
    terminal.clear()
    terminal.play_sound("boot")
    if logo:
        terminal.print_instant(logo)
        terminal.wait(2)
    if boot_text:
        terminal.print_slow(boot_text, config.get("intro_speed"))
    if progress:
        terminal.print_progress_bar(progress)
    terminal.print_slow(ready)
    terminal.wait(2)
    terminal.clear()
    terminal.print_noise_screen(0.5)


def _store(config, key, value):
    """Set a config value quietly (Config.set prints to the terminal)."""
    inner = getattr(config, "config", None)
    if isinstance(inner, dict):
        inner[key] = value
    else:
        config[key] = value


class Countdown:
    """
    A countdown held in a config key and shown in the secondary header.
    It ticks down once per bot reply while `active_key` is true, like the
    cronus_life_support tracker ticks up.
    """
    def __init__(self, config, value_key, active_key):
        self.config = config
        self.value_key = value_key
        self.active_key = active_key

    @property
    def active(self):
        return bool(self.config.get(self.active_key))

    @property
    def value(self):
        try:
            return int(self.config.get(self.value_key, 0))
        except (TypeError, ValueError):
            return 0

    def tick(self):
        if self.active and self.value > 0:
            _store(self.config, self.value_key, self.value - 1)
        return self.value
