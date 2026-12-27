#!/usr/bin/env bash
# setup.sh : one-time install of what the suite needs (Ubuntu / WSL2). Checks first; only installs what is missing.
# Needs network and sudo this once. run_suite.sh works offline afterwards.
set -euo pipefail
need=()
command -v gcc >/dev/null && [ -f /usr/include/stdio.h ] || need+=(build-essential)
command -v python3 >/dev/null || need+=(python3)
{ command -v python3 >/dev/null && python3 -c 'import PIL' 2>/dev/null; } || need+=(python3-pil)
[ -f /usr/include/mgba/core/core.h ] || need+=(libmgba-dev)
if [ ${#need[@]} -eq 0 ]; then
  echo "setup: everything is already installed."
else
  echo "setup: installing ${need[*]}"
  sudo apt-get update
  sudo apt-get install -y "${need[@]}" || {
    echo "setup: install failed. libmgba-dev is in Ubuntu's 'universe' component: sudo add-apt-repository universe" >&2; exit 1; }
fi
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
t="$(mktemp -d)"; trap 'rm -rf "$t"' EXIT
tr -d '\r' < "$HERE/../tools/gbarun.c" > "$t/gbarun.c"
gcc -O2 -o "$t/gbarun" "$t/gbarun.c" -lmgba
echo "setup: OK, gbarun compiles (libmgba $(dpkg-query -W -f='${Version}' libmgba-dev 2>/dev/null || echo unknown))."
