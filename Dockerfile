# syntax=docker/dockerfile:1
#
# muthurGPT container. Builds for linux/amd64 and linux/arm64 (Raspberry Pi 4/5, 64-bit OS):
#   docker buildx build --platform linux/amd64,linux/arm64 -t muthur-gpt .
#
# Targets:
#   runtime (default)  plain terminal: run it inside any terminal emulator
#   crt                adds cool-retro-term, drawn on the host's X11/Wayland screen (Linux/Pi only)

ARG PYTHON_VERSION=3.12
ARG DEBIAN=trixie

# ---- build: compile the audio extension once, ship only wheels -------------
FROM python:${PYTHON_VERSION}-slim-${DEBIAN} AS build
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc libc6-dev libasound2-dev \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-audio.txt /tmp/
RUN pip wheel --no-cache-dir --wheel-dir /wheels \
      -r /tmp/requirements.txt -r /tmp/requirements-audio.txt

# ---- runtime: plain terminal ------------------------------------------------
FROM python:${PYTHON_VERSION}-slim-${DEBIAN} AS runtime
RUN apt-get update \
 && apt-get install -y --no-install-recommends libasound2t64 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

# Non-root user in the audio group so a passed-through /dev/snd works
RUN useradd --create-home --shell /bin/bash --groups audio muthur
WORKDIR /app
COPY . /app
RUN mkdir -p /app/save_files && chown -R muthur:muthur /app/save_files

ENV PYTHONUNBUFFERED=1 \
    TERM=xterm-256color \
    MUTHUR_DISPLAY=stdout
USER muthur
VOLUME ["/app/save_files"]
ENTRYPOINT ["python", "/app/bin/muthur"]
CMD ["--plugin", "montero"]

# ---- crt: cool-retro-term inside the container ------------------------------
FROM runtime AS crt
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends cool-retro-term libgl1 libegl1 fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*
USER muthur
# QT_QUICK_BACKEND=software helps when the GPU isn't reachable from the container
ENV MUTHUR_DISPLAY=crt \
    MUTHUR_RUNNER=local \
    QT_QPA_PLATFORM=xcb
ENTRYPOINT ["/app/bin/muthur-crt", "--"]
CMD ["--plugin", "montero"]
