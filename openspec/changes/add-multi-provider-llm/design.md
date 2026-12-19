# Design

## Context

See proposal.md for motivation. Today `bots.py` holds one `GPTBot` that builds an OpenAI
client, and `controller.reload_bot()` rebuilds a `GPTBot` directly, ignoring the CLI
arguments. Audio is imported at module load (`simpleaudio`). `--mute` crashes in
`print_slow` because `play_sound` returns `None`. Terminal width comes from
`os.get_terminal_size()`, which raises when there is no TTY.

What we measured on the GM's Mac (macOS 27, Apple Silicon):

| Plugin prompt | Apple FM tokens | Fits in 8192? |
|---|---|---|
| montero | 927 | yes |
| fort_nebraska | 4778 | yes, ~3.4k left for chat |
| cronus | 5764 | yes, ~2.4k left for chat |

The Apple model ran all three in character, but it gave out a secret override code
unprompted on Cronus, so it is weaker at keeping game secrets than the hosted models.

## Goals / Non-Goals

**Goals**
- One `ChatBot` interface; each provider is a small class behind a factory.
- Keep every existing plugin hook (`build_prompt`, `filter_*`, `get_test_reply`) unchanged.
- Container runs anywhere Docker runs, including a Pi 5, with no code changes.

**Non-Goals**
- Streaming tokens to the screen (the typewriter effect already paces output).
- Tool use or function calling.
- Driving the Copilot chat product itself. There is no supported third-party API for
  Copilot Chat, so "Copilot" here means GitHub Models.

## Decisions

1. **Provider classes, not one generic client.**
   - `OpenAIChatBot` handles `openai`, `github` and `openai_compatible`. They share one
     wire format; only base URL, key and default model differ.
   - `OllamaBot` uses Ollama's native `/api/chat`, not its `/v1` shim. Only the native
     API accepts `options.num_ctx`, and Ollama's default context is smaller than the
     Cronus prompt (~5.8k tokens), which the `/v1` shim would silently truncate.
     It talks HTTP through `httpx`, (the `httpx2` client that both the `openai` and `anthropic` SDKs already depend on), so no new dependency.
   - `ClaudeBot` uses the official `anthropic` SDK. It defaults to `claude-opus-5-5`,
     `effort: low` (short in-character replies don't benefit from deeper thinking), and
     server-side refusal fallbacks (`fallbacks: "default"`) so a declined turn is retried on
     a fallback model rather than ending the reply. Credentials use the SDK chain
     (`ANTHROPIC_API_KEY` or an `ant auth login` profile).
   - `AppleBot` uses the official `apple-fm-sdk`, imported lazily so other platforms never
     load it. The SDK session is async; we run each call with `asyncio.run`.
   - Alternatives: LiteLLM or similar meta-clients. Rejected: heavy dependency on a Pi,
     and they hide the Ollama `num_ctx` and Claude refusal details we need.

2. **History lives in the base class.** `ChatBot` owns `system_prompt` and `history`
   (list of `{role, content}`), and each provider only implements `_complete(messages)`.
   On a context-window error the base class drops the oldest user/assistant pair and
   retries once (requirement "Small context windows"). Apple's session is stateful, so
   `AppleBot` rebuilds a session from instructions plus a flattened transcript on each call.

3. **Settings resolution.** A `ProviderSettings` dataclass is resolved once at startup:
   CLI flag → `MUTHUR_*` env → config (plugin over global) → provider default. It is kept
   on the controller, so `!set` rebuilds the bot with the same settings.
   `openai_model` and `openai_api_key` keep working for `provider: openai`.

4. **Errors become an in-universe line.** Provider classes raise `ProviderError` with a
   short reason. The controller prints `SIGNAL LOST. UPLINK UNAVAILABLE.`, or
   `QUERY REJECTED BY SECURITY PROTOCOL.` for refusals and guardrails, and keeps looping.
   With `--debug-errors` (or `debug_errors: true`) it also prints the underlying exception.

5. **Apple bridge.** `bin/apple-fm-bridge` is a stdlib `http.server` that exposes
   `POST /v1/chat/completions` and `GET /v1/models` on `127.0.0.1:11535` by default
   (`--host 0.0.0.0` for Docker or the LAN). It reuses `AppleBot`. Alternative: the
   built-in `fm` CLI. Rejected for now: it needs `sudo fm license` first and offers no HTTP API.

6. **CRT display.** `bin/muthur-crt` tries cool-retro-term, then Ghostty with a bundled GLSL
   shader, then plain stdout. The Homebrew cask for cool-retro-term was disabled (Gatekeeper),
   so Ghostty is the macOS route. Qt parses options such as `-plugin` anywhere on its command
   line, even after `-e`, so the MU/TH/UR command is passed to cool-retro-term in an
   environment variable (`MUTHUR_CRT_CMD`), not as arguments. A `crt` image target installs
   Debian's cool-retro-term for Linux/Pi desktops (X11 socket and `/dev/dri` passed in).
   Running GUI apps from Docker on macOS isn't practical, so there `--container` wraps
   `docker compose run` in a host CRT window instead.

7. **Audio.** `simpleaudio` is imported inside a `try`. If the import fails, or opening a
   sound raises, the terminal switches itself to mute. `play_sound` always returns an
   object with `is_playing()`/`stop()` (a null object when muted), which fixes the `--mute` crash.

8. **Container.**
   - `python:3.12-slim` base with `libasound2` and sound support installed. Runs as a
     non-root user in the `audio` group. Built multi-arch with `docker buildx`.
   - In `compose.yaml`, the `muthur` service has `stdin_open`/`tty`, saves go to a volume,
     and `extra_hosts: host.docker.internal:host-gateway` lets it reach host services.
   - The `ollama` service runs under profile `local`.
   - On a Mac, prefer the host's Ollama (Metal GPU) over the containerised one (CPU only).

## Risks / Trade-offs

- [Apple model leaks secrets / small context] → Documented in the README as best for
  short-prompt plugins (Montero) or casual use. Turn trimming keeps it running.
- [GitHub Models rate limits on free/Copilot tiers] → Errors stay in character; docs
  suggest a `*-mini` model. The endpoint could not be called live during this change (the
  sandbox blocked it), so the README gives a one-line test.
- [Pi performance] → On a Pi 5 (8GB), 1–4B models take seconds per reply, and the ~5.8k-token
  Cronus prompt takes a long first prompt evaluation. Docs recommend `qwen3:1.7b` / `gemma3:1b`,
  `keep_alive` to keep the prompt cached, or pointing the Pi at a Mac or PC on the LAN.
- [Python 3.15 on the host] → `simpleaudio` and `apple-fm-sdk` may lack wheels. Both live in
  optional requirement files, and the core runs without them; the docs recommend Python 3.13.

## Migration Plan

No migration needed: the default provider is still `openai` and old config keys work. To
roll back, check out `main`.
