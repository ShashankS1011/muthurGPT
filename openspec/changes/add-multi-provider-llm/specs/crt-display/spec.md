## ADDED Requirements

### Requirement: CRT display by default
The launcher SHALL open MU/TH/UR in a CRT-style terminal (scanlines, curvature, phosphor
glow) when one is available. It SHALL try cool-retro-term first, then Ghostty with the
bundled CRT shader, and SHALL pass all arguments after `--` unchanged to MU/TH/UR.

#### Scenario: cool-retro-term installed
- **WHEN** the operator runs `bin/muthur-crt -- --plugin venator` on a Pi with cool-retro-term installed
- **THEN** a full-screen cool-retro-term window opens with the green scanline profile, running the Venator plugin

#### Scenario: Arguments that look like toolkit options
- **WHEN** MU/TH/UR arguments include options such as `--plugin`
- **THEN** they reach MU/TH/UR intact and are not consumed by the terminal emulator

### Requirement: Standard output as an option
The operator SHALL be able to choose plain output in the current terminal with `--stdout`
or `MUTHUR_DISPLAY=stdout`. When no CRT terminal is found and CRT was not required, the
launcher SHALL warn and fall back to plain output. When CRT was required (`--display crt`),
it SHALL exit with an error naming what to install.

#### Scenario: No CRT terminal
- **WHEN** neither cool-retro-term nor Ghostty is installed and the display is `auto`
- **THEN** a warning is printed and MU/TH/UR runs in the current terminal

### Requirement: CRT inside the container
The project SHALL provide an image variant that runs cool-retro-term inside the container
and draws on the host's X11 display (Linux/Raspberry Pi), and a launcher mode that runs
the containerised terminal inside a host CRT window (any OS with Docker).

#### Scenario: Container on a Pi desktop
- **WHEN** the operator runs the compose CRT overlay after `xhost +local:`
- **THEN** a cool-retro-term window opens on the Pi's screen, running MU/TH/UR
