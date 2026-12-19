# MU/TH/UR at the table: Raspberry Pi setup

A Raspberry Pi 5 with a monitor (an old 4:3 screen looks best), a USB keyboard and a speaker makes a self-contained terminal that players can walk up to.

## Hardware

| Part | Notes |
|---|---|
| Raspberry Pi 5, 8 GB (16 GB if you want a 4B model locally) | A Pi 4 (8 GB) works with 1B models, slowly |
| 64-bit Raspberry Pi OS (Bookworm or later) with desktop | The container image is `linux/arm64` |
| Active cooler | Sustained inference heats the Pi up |
| NVMe or a fast SD card | Model loading speed |
| Speaker on the 3.5 mm / HDMI / USB audio | Optional, for the typing and alarm sounds |

## Choose where the model runs

| Option | Speed on a Pi 5 | Offline | Notes |
|---|---|---|---|
| Ollama on the Pi, `gemma3:1b` or `qwen3:1.7b` | a few seconds per reply | yes | Weakest role-play, may bend scenario rules |
| Ollama on the Pi, `llama3.2:3b` | slower; the long Cronus prompt takes a while on the first turn | yes | Better voice |
| Ollama on a Mac/PC on the LAN | fast | LAN only | `OLLAMA_HOST=http://studio.local:11434`, start Ollama there with `OLLAMA_HOST=0.0.0.0 ollama serve` |
| Apple FM bridge on a Mac | fast | LAN only | `MUTHUR_PROVIDER=openai_compatible`, `MUTHUR_BASE_URL=http://mac.local:11535/v1` |
| Claude / GitHub Models | fast | no | Needs the venue's internet |

`keep_alive` (default `30m`) keeps the model and the prompt loaded between questions, so only the first reply is slow. Warm it up before players arrive by asking one question.

## Install

```bash
# Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker "$USER"   # log out and back in

# CRT terminal on the host (recommended: GPU accelerated, no X11 passthrough)
sudo apt install cool-retro-term

git clone https://github.com/abuxton/muthurGPT.git && cd muthurGPT
cp .env.example .env   # set MUTHUR_PROVIDER / MUTHUR_PLUGIN / keys
docker compose build
docker compose --profile local up -d ollama
docker compose exec ollama ollama pull gemma3:1b   # while online
```

## Run

Pick one:

```bash
# A. cool-retro-term on the Pi, MU/TH/UR in the container (recommended)
bin/muthur-crt --container -- --plugin venator

# B. everything in the container, cool-retro-term drawn on the Pi's screen
xhost +local:
docker compose -f compose.yaml -f compose.crt.yaml -f compose.audio.yaml run --rm muthur --plugin venator

# C. plain terminal (SSH, or a console with no desktop)
docker compose -f compose.yaml -f compose.audio.yaml run --rm muthur --plugin venator
```

## Start at boot (kiosk)

Create `~/.config/autostart/muthur.desktop` so the terminal opens full screen when the desktop starts:

```ini
[Desktop Entry]
Type=Application
Name=MU/TH/UR
Exec=/home/pi/muthurGPT/bin/muthur-crt --container -- --plugin venator
X-GNOME-Autostart-enabled=true
```

The GM can change acts and flags live with `!set act 2` etc. Saves go to the `saves` volume (`!save act2`, then `--save act2` to resume).

## Troubleshooting

- **`SIGNAL LOST. UPLINK UNAVAILABLE.`**: the model server isn't reachable. Run with `--debug-errors` to see why. Check `docker compose --profile local ps` and that the model is pulled (`docker compose exec ollama ollama list`).
- **No sound**: use the `compose.audio.yaml` overlay and check `aplay -l` on the host. The terminal mutes itself when `/dev/snd` is missing.
- **CRT window doesn't open from the container**: run `xhost +local:` in the desktop session, and check `echo $DISPLAY` (usually `:0`).
- **Text too small or too wide**: increase the font size in cool-retro-term's settings. Aim for 64-100 columns.
