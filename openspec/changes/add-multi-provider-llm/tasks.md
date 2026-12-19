# Tasks

## 1. Provider layer

- [x] 1.1 Add `ProviderSettings` resolution (CLI → env → config → default) and config keys; verified by `tests/test_settings.py`
- [x] 1.2 Rewrite `bots.py`: base `ChatBot` with history and context-trim retry, `TestBot`, `OpenAIChatBot` (openai/github/openai_compatible), `OllamaBot`, `ClaudeBot`, `AppleBot`, `ProviderError`; verified by `tests/test_bots.py` (fake clients)
- [x] 1.3 Controller: keep settings for `!set` reloads (including `--debug`), in-character error lines on `ProviderError`, clean exit on EOF; verified by `tests/test_controller.py`
- [x] 1.4 CLI flags `--provider`, `--model`, `--base-url`, `--debug-errors`; verified with `bin/muthur --help`

## 2. Terminal robustness

- [x] 2.1 Optional `simpleaudio`, null playback object, mute when `/dev/snd` is missing or the device fails; verified by `tests/test_terminal.py` and a container run with no ALSA noise
- [x] 2.2 Terminal size fallback to 80x24, ANSI clear without `$TERM`; verified by `tests/test_terminal.py`

## 3. Apple Foundation Models

- [x] 3.1 `bin/apple-fm-bridge` OpenAI-compatible server; verified live with `curl` and the `openai_compatible` provider on macOS 27
- [x] 3.2 `--provider apple` live smoke test on the Mac, including a follow-up that used conversation memory

## 4. Packaging and container

- [x] 4.1 `requirements.txt` (core, adds `anthropic`) plus `-audio`, `-apple`, `-dev`; verified by installing into `.venv`
- [x] 4.2 `Dockerfile` (`runtime` and `crt` targets), `.dockerignore`, `compose.yaml` with the `local` Ollama profile, `compose.audio.yaml`, `compose.crt.yaml`, `.env.example`; verified by `docker build` (arm64) and debug runs in the container
- [x] 4.3 Docs: README provider guide, CRT section, container section, `docs/raspberry-pi.md`; verified by review

## 5. CRT display

- [x] 5.1 `bin/muthur-crt` launcher (cool-retro-term → Ghostty + shader → stdout, `--stdout`, `--container`, `--dry-run`); verified by dry runs with stand-in binaries
- [ ] 5.2 `resources/crt/muthur-crt.glsl` Ghostty shader written; verify on a Mac with Ghostty installed (it isn't here)
- [x] 5.3 In-container cool-retro-term: verified under Xvfb with a screenshot, Venator plugin, live `gemma3:1b` via the bundled Ollama (`screenshots/crt-venator-ollama.png`)

## 6. Scenario plugins (issues #1, #2)

- [x] 6.1 `venator` plugin: prompt, config, act/flag UPDATE blocks, title bar, debug replies; verified by `tests/test_scenario_plugins.py`
- [x] 6.2 `greers_labour` plugin: same; verified by `tests/test_scenario_plugins.py`

## 7. Verification

- [x] 7.1 `pytest` passes; `openspec validate add-multi-provider-llm` passes

## Workflow follow-up

- Live-test `github` and `anthropic` with credentials (the sandbox blocked outbound API calls during this change)
- Run the live parts of the GM checklists in issues #1 and #2 with the chosen provider
- Try the Ghostty shader on the Mac (`brew install --cask ghostty`)
- Archive the change with `openspec archive add-multi-provider-llm` once verified
