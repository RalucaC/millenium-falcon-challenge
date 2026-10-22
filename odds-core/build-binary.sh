#!/bin/sh
# Builds the single-file `give-me-the-odds` binary for Linux x86_64 into odds-core/bin/ (committed to git).
# Needs only Docker. Run from anywhere: ./odds-core/build-binary.sh
#
# Built on Debian bookworm (glibc 2.36), not the trixie image of the Dockerfiles (glibc 2.41): a PyInstaller
# binary runs only where glibc is at least as new as on the build machine, so an older one runs on more systems
# (e.g. Ubuntu 24.04 has 2.39). Image and PyInstaller are pinned so every build is the same.
set -eu

IMAGE="python:3.12.15-slim-bookworm@sha256:6a0e06f5ba0b373d051aabd3fffb9b873f27f9a2a3a14bcbe37dee6f0e3bbc70"
PYINSTALLER="pyinstaller==6.22.2"
NAME="give-me-the-odds-linux-x86_64"

cd "$(dirname "$0")"
mkdir -p bin

# Sources are mounted read-only and built in a copy, so no build/, dist/ or .spec is left behind.
docker run --rm --platform linux/amd64 \
    -v "$PWD:/src:ro" -v "$PWD/bin:/out" \
    -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
    "$IMAGE" sh -euc "
        apt-get update -qq && apt-get install -qq -y --no-install-recommends binutils >/dev/null  # objdump, for PyInstaller
        pip install --quiet --no-cache-dir --root-user-action=ignore $PYINSTALLER
        cp -r /src /tmp/odds-core && cd /tmp/odds-core
        pyinstaller --log-level WARN --onefile --name $NAME --paths src give_me_the_odds.py
        cp dist/$NAME /out/$NAME
        chown $(id -u):$(id -g) /out/$NAME
    "

./bin/$NAME ../fixtures/examples/millennium-falcon.json ../fixtures/examples/example2/empire.json >/dev/null
echo "built odds-core/bin/$NAME"
