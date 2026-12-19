# Proposal

## Why

muthurGPT can only talk to OpenAI, so every session needs a paid OpenAI key and an
internet connection. The GM already has Claude, GitHub Copilot, a local Ollama install
and Apple's on-device Foundation Model, and wants the terminal to run offline in a
container on a Raspberry Pi at the game table.

## What Changes

- Add a provider layer so MU/TH/UR can be backed by any of:
  - `anthropic`: Claude through the Anthropic API
  - `ollama`: a local Ollama server (or any OpenAI-compatible local server)
  - `github`: GitHub Models, the inference API included with Copilot plans, using a GitHub token
  - `apple`: Apple Foundation Models on-device (macOS 26+, Apple Intelligence)
  - `openai`: OpenAI, kept as before
  - `openai_compatible`: any other OpenAI-compatible endpoint (LM Studio, llama.cpp, the Apple bridge)
- Select the provider with `--provider` / `MUTHUR_PROVIDER` / config `provider`, with
  `--model` and `--base-url` overrides. The default stays `openai`, so existing configs keep working.
- Add a small host-side bridge that serves the Apple model over an OpenAI-compatible
  HTTP API, so a container (which runs Linux and cannot reach Apple frameworks) can still use it.
- Make audio optional. Fall back to silent mode when the sound library or an audio device
  is missing, and fix the existing crash when `--mute` is used.
- Tolerate a missing TTY or an unknown terminal size (needed in containers).
- Add a multi-arch (amd64/arm64) container image and a compose file with an optional
  Ollama service, plus Raspberry Pi deployment notes.
- Add a CRT display: `bin/muthur-crt` opens MU/TH/UR in cool-retro-term (Linux/Pi) or in
  Ghostty with a bundled CRT shader (macOS), with plain stdout as an option. A `crt` image
  variant runs cool-retro-term inside the container on Linux/Pi desktops.
- Add the `venator` and `greers_labour` scenario plugins from issues #1 and #2, which also
  serve as test material for the providers.
- Add unit tests for provider selection, the bots, the terminal and the new plugins.

## Capabilities

### New Capabilities
- `llm-providers`: choosing and configuring the language model that backs the terminal, and how failures look to players.
- `container-deployment`: running the terminal in a container on a laptop or Raspberry Pi, with or without audio.
- `crt-display`: how the terminal is presented: CRT-style by default, plain output on request.
- `scenario-plugins`: the Venator and Greer's Labour computers, their act and flag behaviour.

### Modified Capabilities
<!-- none: no specs exist yet -->

## Impact

- Code: `muthur_gpt/bots.py` (rewritten as a provider factory), `controller.py`, `app_config.py`,
  `constants.py`, `muthur_terminal.py`, `bin/muthur`, new `bin/apple-fm-bridge`.
- Config: new keys `provider`, `model`, `base_url`, `providers.*`; `openai_model` still honoured.
- Dependencies: adds `anthropic`; `simpleaudio-patched` and `apple-fm-sdk` move to optional requirement files.
- New files: `requirements-*.txt`, `Dockerfile`, `compose*.yaml`, `.env.example`, `.dockerignore`,
  `bin/muthur-crt`, `resources/crt/muthur-crt.glsl`, `muthur_plugins/{venator,greers_labour}/`, `tests/`, `docs/`.
- Upstream: this fork does not track upstream, so no upstream compatibility constraints apply.
