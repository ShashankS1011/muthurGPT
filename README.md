## Overview

**muthurGPT** is a chat bot that simulates an onboard computer such as MU/TH/UR for Alien RPG or other TTRPGs.

This fork runs MU/TH/UR on the language model of your choice: Claude, a local model through Ollama, GitHub Models (included with Copilot), Apple's on-device Foundation Model, OpenAI, or any OpenAI-compatible server. It runs in a container, including on a Raspberry Pi at the game table, and opens in a CRT-style terminal by default.

Original project by [ecattell](https://github.com/ecattell/muthurGPT). This fork does not track upstream.

## Images

![MU/TH/UR in cool-retro-term with a local model](screenshots/crt-venator-ollama.png)
![Example query](screenshots/query.png)
![Example schematic](screenshots/schematic.png)

## Video
[YouTube video of muthurGPT in action](https://youtu.be/2Sh9BtFipck?t=72)

## Quick start

```bash
uv venv -p 3.13 && source .venv/bin/activate     # Python 3.10-3.13
uv pip install -r requirements.txt -r requirements-audio.txt
bin/muthur-crt -- --plugin montero --debug        # CRT terminal, canned replies, no model needed
bin/muthur-crt -- --plugin montero --provider ollama
bin/muthur --plugin montero --provider anthropic  # plain output in the current terminal
bin/muthur                                        # menus: pick a scenario (or free chat), then a provider
```

`--debug` uses canned replies, so you can tune the look without spending tokens.

### Start-up menus and the uplink check

Run `bin/muthur` in a terminal and it asks what you need instead of failing:

- **Scenario:** with no `--plugin`, or one that doesn't exist, you pick from a numbered list of the bundled scenarios. The last entry, `free_chat`, is a plain MU/TH/UR with no adventure loaded, for open questions or a ship you improvise.
- **Provider:** with no `--provider` (and no `MUTHUR_PROVIDER`), muthur checks every provider and lists the ones that answer. If only one does, it uses that; if several do, you choose, with the configured one as the default. If none do, it lists each failure with its fix and exits.
- **Uplink check:** when you did name a provider, it is checked before the session starts. If it doesn't answer (no key, key rejected, server down, model not pulled), a red `!! UPLINK NOT AVAILABLE` notice gives the reason and the fix, and a terminal asks whether to continue anyway.

For kiosks, containers and scripts, `--no-menu` turns the menus off (an unknown `--plugin` is then a clean error, and no `--plugin` means `cronus`). `--no-check` skips the uplink check.

## Choosing a model provider

| Provider | `--provider` | Cost | Offline | Setup |
|---|---|---|---|---|
| Claude | `anthropic` (or `claude`) | Pay per token | No | `ant auth login` (`brew install anthropics/tap/ant`), or set `ANTHROPIC_API_KEY` |
| Local model | `ollama` (default) | Free | Yes | `ollama pull llama3.2:3b` |
| GitHub Models / Copilot | `github` (or `copilot`) | Included with Copilot / free tier, rate limited | No | `COPILOT_GITHUB_TOKEN`, `GH_TOKEN` or `GITHUB_TOKEN` (needs `models: read`), or `gh auth login` |
| Apple Foundation Model | `apple` | Free, on-device | Yes | macOS 26+, Apple Intelligence on, `uv pip install -r requirements-apple.txt` |
| OpenAI | `openai` | Pay per token | No | `OPENAI_API_KEY` |
| Anything OpenAI-compatible | `openai_compatible` | - | Depends | `--base-url http://host:port/v1` (LM Studio, llama.cpp, the Apple bridge) |

Pick one with `--provider`, the `MUTHUR_PROVIDER` environment variable, or `"provider"` in `config.json`. Override the model with `--model` / `MUTHUR_MODEL`, and the endpoint with `--base-url` / `MUTHUR_BASE_URL`. Per-provider defaults live in the `providers` block of `config.json`:

```json
"providers": {
  "anthropic": {"model": "claude-opus-5-5", "effort": "low", "fallbacks": true},
  "ollama": {"model": "llama3.2:3b", "num_ctx": 8192, "keep_alive": "30m"},
  "github": {"model": "openai/gpt-4.1-mini"}
}
```

### Which one should I use?

There's no reason to pay for OpenAI if you already have other options. Rough guide:

- **Claude** gives the best in-character play: it keeps the terse terminal voice and keeps plugin secrets (override codes, Special Order 966). It defaults to `claude-opus-5-5` at `effort: low`, which keeps replies quick and cheap for short terminal answers. Use `--model claude-haiku-5-5` for a cheaper session. The large plugin prompt is cached between turns, so you only pay full price for it once every few minutes. Refusal fallbacks are on: if a dark-themed turn is declined, the API retries it on a fallback model. Turn them off with `"fallbacks": false`.
- **Ollama** is free and works offline, which makes it the natural choice for a Raspberry Pi at the table. Small models (1-4B) drift out of character more and may leak secrets. Use the biggest model your hardware runs at an acceptable speed, or run Ollama on a stronger machine and point the Pi at it with `--base-url`.
- **GitHub Models** comes with Copilot, so it costs nothing extra, but it has per-minute and per-day rate limits. Fine for a session, though hitting a limit mid-scene is possible. *Copilot Chat itself has no API for third-party apps, so "Copilot" here means GitHub Models.*
- **Apple Foundation Model** is free, private and fast on Apple Silicon. Its context window is 8,192 tokens: the Cronus prompt alone uses about 5,800, so long sessions drop the oldest turns automatically. In testing it held the voice well but gave away a secret override code unprompted. Best for short-prompt plugins (Montero, Venator, Greer's Labour) or quick prep. The ALIEN RPG scenario plugins (Venator, Greer's Labour) are described in [docs/scenario-plugins.md](docs/scenario-plugins.md).

If a provider fails mid-session (network down, rate limit, refusal), MU/TH/UR prints an in-character line such as `SIGNAL LOST. UPLINK UNAVAILABLE.` and keeps running. The first failure also prints the real reason and its fix once, in brackets. Add `--debug-errors` to see every error.

### Apple Foundation Model from a container or another machine

Containers run Linux and can't load Apple frameworks. Run the bridge on the Mac and point the terminal at it:

```bash
bin/apple-fm-bridge                                   # http://127.0.0.1:11535/v1
bin/apple-fm-bridge --host 0.0.0.0 --token s3cret     # for containers/the LAN (use a token)
muthur --provider openai_compatible --base-url http://host.docker.internal:11535/v1 --api-key s3cret
```

## CRT display

`bin/muthur-crt` opens MU/TH/UR in a CRT-style terminal and passes everything after `--` to `muthur`:

1. **cool-retro-term**: Linux and Raspberry Pi (`sudo apt install cool-retro-term`). Uses the built-in *Green Scanlines* profile; change it with `MUTHUR_CRT_PROFILE`.
2. **Ghostty** with the bundled shader `resources/crt/muthur-crt.glsl` (curvature, scanlines, green phosphor, glow). This is the macOS route: `brew install --cask ghostty`. The cool-retro-term Homebrew package was disabled in 2026 because it fails Gatekeeper.
3. Otherwise it falls back to the current terminal.

```bash
bin/muthur-crt -- --plugin venator               # CRT if available (default)
bin/muthur-crt --stdout -- --plugin venator      # plain output in this terminal
bin/muthur-crt --container -- --plugin venator   # CRT window running the container
bin/muthur-crt --windowed --dry-run -- --debug   # see what it would run
```

`MUTHUR_DISPLAY=stdout` makes plain output the default. Use a large font: the ASCII art needs at least 64 columns, and more than 100 looks too small.

## Container and Raspberry Pi

```bash
cp .env.example .env                                  # choose provider, plugin, keys
docker compose --profile local up -d ollama           # optional bundled local model server
docker compose exec ollama ollama pull llama3.2:3b    # once, while online
docker compose run --rm muthur --plugin venator       # plain terminal in the container
```

- Sound: add `-f compose.audio.yaml` on Linux/Pi to pass through `/dev/snd`. Without it the terminal runs muted.
- CRT inside the container (Linux/Pi with a desktop): `xhost +local:` then `docker compose -f compose.yaml -f compose.crt.yaml run --rm muthur`.
- Docker on a Mac can't open windows, so use `bin/muthur-crt --container` instead. On a Mac, use the host's Ollama (GPU accelerated) with `OLLAMA_HOST=http://host.docker.internal:11434`.
- Save files live in the `saves` volume.
- Multi-arch build: `docker buildx build --platform linux/amd64,linux/arm64 -t muthur-gpt .`

Full table setup (Pi model sizes, kiosk autostart, audio): [docs/raspberry-pi.md](docs/raspberry-pi.md).

## Setup notes

### Config
You can configure MU/TH/UR plugins for different acts and story points. For example, the Cronus plugin can be configured to acknowledge that the characters have already woken from cryo. Take a look at the config file to see what else is configurable.

Each plugin can have its own overrides in the config. When running in the context of a plugin, plugin values are used instead of the config defaults if both exist. For a simple example, the Fort Nebraska plugin replaces the title bar with A.P.O.L.L.O. instead of MU/TH/UR.

### API keys
Keys come from each provider's environment variable (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `COPILOT_GITHUB_TOKEN` / `GH_TOKEN` / `GITHUB_TOKEN`) or its own CLI login (`ant auth login`, `gh auth login`). `--api-key` and the `openai_api_key` config key still work, but environment variables are safer. Keys are never written to save files. If you use a paid API, disable auto-refill on the account and add credit in small amounts.

### Tests
```bash
uv pip install -r requirements-dev.txt && python -m pytest
```

## Plugins

### What is a plugin?
A plugin in **muthurGPT** can be loaded to initialize MU/TH/UR in different contexts. For example, on the Cronus or Montero in Chariot of the Gods. I've designed this package to allow new plugins to be installed without reinventing the wheel.

### Bundled plugins

| Plugin | Computer | Scenario |
|---|---|---|
| `montero`, `cronus`, `cronus_life_support` | MU/TH/UR 6500 / 2000 | *Chariot of the Gods* |
| `fort_nebraska` | A.P.O.L.L.O. | *Destroyer of Worlds* |
| `venator` | AUGUR, USS *Venator* | *Venator* one-shot ([#1](https://github.com/abuxton/muthurGPT/issues/1)) |
| `greers_labour` | ABEL, Greer's Labour (ST-206) | *Greer's Labour* one-shot ([#2](https://github.com/abuxton/muthurGPT/issues/2)) |
| `greers_marshal`, `greers_dock` | BUREAU LINK, DOCK CONTROL | *Greer's Labour* one-shot ([#2](https://github.com/abuxton/muthurGPT/issues/2)) |
| `montero_venator`, `montero_greers` | MU/TH/UR 6500, USCSS *Montero* | *Venator* ([#3](https://github.com/abuxton/muthurGPT/issues/3)) and *Greer's Labour* ([#4](https://github.com/abuxton/muthurGPT/issues/4)) |
| `free_chat` | MU/TH/UR 6000 | None: free chat |

`venator` and `greers_labour` are driven by `act` plus story flags: `!set act 2`, `!set umbilical_cut true`, `!set fortitudo_eta 25`. Each flag changes both the prompt and the title bar.

### How to install a plugin
- Drag and drop the new plugin directory into your muthur_plugins directory.
- Only do so from trusted sources, since plugins run with your API keys.

### How to create a plugin
- You can quickly add additional story contexts beyond the Cronus/Montero for MU/TH/UR to run in.
- Duplicate the ``muthur_plugins/template`` directory, and rename it to a name of your choice.
- Update and rename the copied ``template_prompt.txt`` to include whatever scenario-specific information MU/TH/UR needs to have. (and rename it to ``<YOURNAME>_prompt.txt``)
- In the copied template version of ``__init__.py``, rename ``TemplatePlugins`` to ``<YOURNAME>Plugin`` and ``NAME`` to be ``<YOURNAME>``.
- If you need it, edit your template's ``config.json`` to add more variability
- Add a ``get_help()`` method that returns the queries your terminal can answer, so players can type ``help``.
- You're good to go! For most cases, I would suggest using the Montero plugin as reference. If you want to do advanced behavior, such as filtering input/output to display maps, then you can use the cronus or cronus_life_support plugins as reference instead.

## Help for players
Players can type `help`, `?`, `menu` or `commands` at any terminal to see the queries it can answer right now, then type a number to send one. Queries for later acts stay hidden until the GM unlocks them with `!set`. Help makes no model call. See [docs/scenario-plugins.md](docs/scenario-plugins.md#help-screens).

## Ending a session
Players can also end the session in plain words: `exit`, `quit`, `logout`, `log off`, `end session` or `shut down terminal`. The terminal asks `TERMINATE SESSION? (Y/N)` first, so a stray "quit" mid-scene doesn't end the game; `Y` signs off with `SESSION TERMINATED.` and auto-saves, anything else returns to the prompt. Like help, this is answered locally and makes no model call. The phrases are configurable as `exit_words` in `config.json` (an empty list turns plain-words exit off), and a plugin can refuse the exit in character when the story wants the players stuck at the terminal — see [docs/scenario-plugins.md](docs/scenario-plugins.md#refusing-an-exit). Ctrl-C / Ctrl-D still end and auto-save as before.

## Commands
While running the program, the user may use commands to interact with the tool. As of now, the following commands are implemented:
 - ``!print`` prints the full config. ``!print key`` prints just one specific key and value.
 - ``!set key value`` allows you to set a new value to a key. If you wish to add a new key, add a third argument - True (``!print key value True``)
 - ``!exit`` ends the session and auto-saves, as if you used keyboard interrupt. It is not refused by a plugin, so the GM can always get out
 - ``!save`` allows you to save the current status of the interaction. Use ``!save name`` to choose you name for the savefile

## Outstanding work

Planned work is tracked as [GitHub issues](https://github.com/abuxton/muthurGPT/issues). Roughly in priority order:

- [#12](https://github.com/abuxton/muthurGPT/issues/12) Scripted replies: print exact GM-defined text instead of asking the model
- [#13](https://github.com/abuxton/muthurGPT/issues/13) Configurable prompts with placeholders filled from config
- [#14](https://github.com/abuxton/muthurGPT/issues/14) Standard variant definitions in plugin config
- [#15](https://github.com/abuxton/muthurGPT/issues/15) Two output streams: MU/TH/UR display for players, diagnostics for the GM
- [#16](https://github.com/abuxton/muthurGPT/issues/16) More plugin tests for cronus, cronus_life_support, montero and fort_nebraska
- [#18](https://github.com/abuxton/muthurGPT/issues/18) GM mode: the GM answers player queries as MU/TH/UR from a second console, no model
