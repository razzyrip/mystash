#!/bin/sh
# myStash installer for macOS and Linux – no admin rights needed.
#
#   curl -LsSf https://raw.githubusercontent.com/razzyrip/mystash/main/install.sh | sh
#
#   or from a clone (also works for private forks):
#   git clone https://github.com/razzyrip/mystash && sh mystash/install.sh
#
# What it does: installs `uv` (a tiny Python tool manager) if missing, installs myStash with it
# (uv brings its own Python when needed), then starts the guided setup `mystash install`.
# Options are passed on:  ... | sh -s -- --yes --clients claude-code,gemini-cli
# Environment: MYSTASH_SOURCE – what to install (default: this clone when run from one, else the GitHub repo)
set -eu

HERE="$(cd "$(dirname "$0")" 2>/dev/null && pwd || echo .)"
if [ -n "${MYSTASH_SOURCE:-}" ]; then SOURCE="$MYSTASH_SOURCE"
elif [ -f "$HERE/pyproject.toml" ] && grep -q '^name = "mystash"' "$HERE/pyproject.toml"; then SOURCE="$HERE"
else SOURCE="git+https://github.com/razzyrip/mystash"   # → "mystash" once it is published on PyPI
fi
say() { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31mError:\033[0m %s\n' "$*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || die "curl is required."

if ! command -v uv >/dev/null 2>&1; then
  if [ -x "$HOME/.local/bin/uv" ]; then
    PATH="$HOME/.local/bin:$PATH"
  else
    say "Installing uv (Python tool manager, https://docs.astral.sh/uv/)"
    curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null || die "uv installation failed."
    PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  fi
fi
export PATH

say "Installing myStash"
# Corporate networks often inspect TLS with their own CA – then retry with the OS certificate store.
uv tool install --reinstall --quiet "$SOURCE" 2>/dev/null \
  || UV_SYSTEM_CERTS=1 UV_NATIVE_TLS=1 uv tool install --reinstall --quiet "$SOURCE" \
  || die "installing myStash failed (see above)."
uv tool update-shell >/dev/null 2>&1 || true   # puts ~/.local/bin on PATH for new terminals
BIN="$(uv tool dir --bin 2>/dev/null || echo "$HOME/.local/bin")"
PATH="$BIN:$PATH"

# The script itself is read from a pipe – give the setup wizard the real keyboard.
if (exec </dev/tty) 2>/dev/null; then
  exec "$BIN/mystash" install "$@" < /dev/tty
else
  exec "$BIN/mystash" install --yes "$@"
fi
