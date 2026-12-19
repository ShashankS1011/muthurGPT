## ADDED Requirements

### Requirement: Container image for laptop and Raspberry Pi
The project SHALL provide a container image that builds for `linux/amd64` and
`linux/arm64` (Raspberry Pi 4/5 with a 64-bit OS) and starts the interactive terminal,
with plugin, provider, model and base URL set through environment variables or arguments.

#### Scenario: Run on a Raspberry Pi
- **WHEN** the operator runs `docker compose run --rm muthur` on a 64-bit Raspberry Pi OS host
- **THEN** the MU/TH/UR boot sequence starts in that terminal

### Requirement: Optional bundled local model
The project SHALL offer a compose profile that starts an Ollama server alongside the
terminal, with models stored in a named volume, so the table can run without internet
access once a model has been pulled.

#### Scenario: Offline table
- **WHEN** the operator starts the `local` profile after pulling a model once
- **THEN** the terminal answers queries with the network disconnected

### Requirement: Audio is optional
The terminal SHALL run silently, without error, when the sound library is not installed,
no audio device is available, or `--mute` is given. When the host's sound device is passed
into the container, sound effects SHALL play.

#### Scenario: No sound device in the container
- **WHEN** the container starts without `/dev/snd`
- **THEN** the terminal runs with sound disabled and no error is shown

#### Scenario: Mute flag
- **WHEN** the operator runs `muthur --mute`
- **THEN** replies print without sound and without crashing

### Requirement: Works without a known terminal size
The terminal SHALL fall back to an 80x24 layout when the terminal size cannot be read.

#### Scenario: Size unavailable
- **WHEN** the terminal size cannot be determined
- **THEN** headers and bars are drawn 80 columns wide

### Requirement: Save files persist
Save files written inside the container SHALL be stored on a mounted volume so they
survive container restarts.

#### Scenario: Resume after restart
- **WHEN** the GM saves with `!save act2`, restarts the container and runs with `--save act2`
- **THEN** the session resumes with the saved story flags
