#!/bin/sh
# Runs Enhance Speech on files. The first run fetches the app and its Python packages into ~/.enhance-speech;
# the first file processed downloads the AI models (about 2 GB).
#
#   enhance.sh <file>... [options]   enhance files (see --help)
#   enhance.sh --status              say what is installed, and change nothing
#   enhance.sh --update              fetch the newest version of the app
set -e

HOME_DIR="${ENHANCE_SPEECH_HOME:-$HOME/.enhance-speech}"
APP="$HOME_DIR/app"
REPO="https://github.com/AnubhavChaturvedi-GitHub/enhance-speech.git"
PY="$APP/.venv/bin/python"

missing=""
for tool in git ffmpeg ffprobe uv; do
  command -v "$tool" >/dev/null 2>&1 || missing="$missing $tool"
done

if [ "$1" = "--status" ]; then
  [ -d "$APP/.git" ] && echo "app: installed at $APP" || echo "app: not installed yet (a small download)"
  [ -x "$PY" ] && echo "python packages: installed" || echo "python packages: not installed yet (about 1 GB, a few minutes)"
  [ -f "$APP/models/bandit_v2/model.pt" ] || [ -n "$(ls "$APP/models" 2>/dev/null)" ] \
    && echo "models: downloaded" || echo "models: not downloaded yet (about 2 GB, on the first file)"
  [ -z "$missing" ] && echo "tools: ok" || echo "tools missing:$missing"
  df -h "$HOME" | awk 'NR==2 {print "free disk: " $4}'
  exit 0
fi

if [ -n "$missing" ]; then
  echo "Enhance Speech needs these tools, which were not found:$missing" >&2
  echo "On a Mac: brew install$(echo "$missing" | sed 's/ ffprobe//')   (ffprobe comes with ffmpeg)" >&2
  echo "uv elsewhere: https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 2
fi

install_packages() {
  [ -x "$PY" ] || uv venv --python 3.12 "$APP/.venv" >&2
  uv pip install --python "$PY" -r "$APP/requirements.txt" >&2
}

if [ "$1" = "--update" ]; then
  [ -d "$APP/.git" ] || { echo "Nothing to update: the app is not installed yet." >&2; exit 1; }
  git -C "$APP" pull --ff-only >&2
  install_packages
  echo "Enhance Speech is up to date." >&2
  exit 0
fi

if [ ! -d "$APP/.git" ]; then
  echo "Fetching Enhance Speech into $APP" >&2
  mkdir -p "$HOME_DIR"
  git clone --quiet --depth 1 "$REPO" "$APP" >&2
fi
if [ ! -x "$PY" ]; then
  echo "Installing Python packages (about 1 GB, once)" >&2
  install_packages
fi

# Not a cd: file paths given on the command line stay relative to where the caller is.
PYTHONPATH="$APP" exec "$PY" -m server.cli "$@"
