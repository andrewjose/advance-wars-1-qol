#!/usr/bin/env bash
# run_suite.sh [--quick|--full] [--rom PATH] [--base PATH] [--jobs N]
# Local test suite for "Advance Wars 1 QoL - threat range". Expects <project>/{local-suite,test,tools,base} and the build in
# "<project>/Advance Wars 1 QoL v*/". Originals are only read: everything is copied to ~/aw1-qol-suite and run there.
# Exit 0 = no new failures, 1 = new failures, 2 = could not run.
set -euo pipefail
die(){ echo "run_suite: $*" >&2; exit 2; }

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJ="$(cd "$HERE/.." && pwd)"
MODE=quick; ROM=""; BASE=""; JOBS="$(nproc)"
while [ $# -gt 0 ]; do
  case "$1" in
    --quick) MODE=quick ;;
    --full)  MODE=full ;;
    --rom)   [ $# -ge 2 ] || die "--rom needs a path"; ROM="$2"; shift ;;
    --base)  [ $# -ge 2 ] || die "--base needs a path"; BASE="$2"; shift ;;
    --jobs)  [ $# -ge 2 ] || die "--jobs needs a number"; JOBS="$2"; shift ;;
    -h|--help) sed -n '2,5p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) die "unknown option '$1' (try --help)" ;;
  esac
  shift
done

# ---- inputs
[ -n "$BASE" ] || BASE="$PROJ/base/Advance Wars (USA).gba"
[ -f "$BASE" ] || die "base ROM not found: $BASE (put it there or pass --base PATH)"
if [ -z "$ROM" ]; then
  while IFS= read -r -d '' f; do
    if [ -z "$ROM" ] || [ "$f" -nt "$ROM" ]; then ROM="$f"; fi
  done < <(find "$PROJ" -type f -iname '*.gba' -path "$PROJ/Advance Wars 1 QoL v*/*" -print0)
  [ -n "$ROM" ] || die "no *.gba found under \"$PROJ/Advance Wars 1 QoL v*/\" (pass --rom PATH)"
fi
[ -f "$ROM" ] || die "ROM not found: $ROM"

BASE_SHA1=d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65
GOT="$(sha1sum < "$BASE" | cut -d' ' -f1)"
echo "base ROM : $BASE"
echo "  SHA-1    $GOT"
[ "$GOT" = "$BASE_SHA1" ] || die "wrong base ROM: need Advance Wars (USA) Rev 0, SHA-1 $BASE_SHA1"
echo "test ROM : $ROM"
echo "  SHA-1    $(sha1sum < "$ROM" | cut -d' ' -f1)"

# ---- dependencies (no network is used from here on)
missing=""
command -v gcc >/dev/null     || missing="$missing gcc"
command -v python3 >/dev/null || missing="$missing python3"
command -v python3 >/dev/null && { python3 -c 'import PIL' 2>/dev/null || missing="$missing python3-pil"; }
[ -f /usr/include/mgba/core/core.h ] || missing="$missing libmgba-dev"
[ -z "$missing" ] || die "missing:$missing. Run once (needs network):  bash \"$HERE/setup.sh\""

# ---- fresh work folder on the Linux side
TOP="${AW1_SUITE_WORK:-$HOME/aw1-qol-suite}"
if [ -d "$TOP" ] && [ ! -f "$TOP/.aw1-suite" ] && [ -n "$(ls -A "$TOP")" ]; then
  die "$TOP exists, is not empty and was not made by this suite; set AW1_SUITE_WORK to another folder"
fi
mkdir -p "$TOP"; touch "$TOP/.aw1-suite"
if command -v flock >/dev/null; then exec 9>"$TOP/lock"; flock -n 9 || die "another suite run is using $TOP"; fi
W="$TOP/work"
rm -rf "$W"; mkdir -p "$W/test" "$W/tools" "$W/tmp"
[ -d "$PROJ/test" ] && [ -d "$PROJ/tools" ] || die "expected \"$PROJ/test\" and \"$PROJ/tools\""
(cd "$PROJ/test" && cp ./*.py ./*.sh "$W/test/" && cp -r scripts expected "$W/test/")
mkdir -p "$W/src"; cp "$PROJ/src/config.h" "$W/src/"   # drawcheck.py reads the build settings
cp "$PROJ/tools/gbarun.c" "$PROJ/tools/run.py" "$W/tools/"
# copies edited on Windows may carry CR line endings, which bash cannot run
find "$W/test" "$W/tools" -type f -exec sed -i 's/\r$//' {} +
chmod +x "$W/test"/*.sh "$W/test"/*.py
cp "$BASE" "$W/base.gba"; cp "$ROM" "$W/rom.gba"; chmod u+w "$W/base.gba" "$W/rom.gba"

# ---- build the headless emulator runner against the installed libmgba
MGBA_VERSION="$(dpkg-query -W -f='${Version}' libmgba-dev 2>/dev/null || echo unknown)"
export MGBA_VERSION
echo "building gbarun (libmgba $MGBA_VERSION) ..."
if ! gcc -O2 -o "$W/tools/gbarun" "$W/tools/gbarun.c" -lmgba 2> "$W/gbarun-build.log"; then
  head -30 "$W/gbarun-build.log" >&2
  die "gbarun did not compile against libmgba $MGBA_VERSION. It was built and tested only with 0.10.2 (Ubuntu 24.04);
0.9.x (Ubuntu 22.04) is expected to work but has not been tested. Full log: $W/gbarun-build.log"
fi

rc=0
python3 "$HERE/suite_runner.py" "$W" "$MODE" "$ROM" "$PROJ/results" "$HERE/known-issues.txt" "$JOBS" || rc=$?
echo "work folder (screenshots, logs): $W"
exit "$rc"
