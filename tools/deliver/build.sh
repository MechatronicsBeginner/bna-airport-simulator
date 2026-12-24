#!/bin/bash
# Builds the Windows version and puts it into pieces that fit through the file tools.
# usage: tools/deliver/build.sh "Version 1" [folder for the result]
set -e
version=$1
result=${2:-/mnt/project-files/builds}/$version
godot=${GODOT:-/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64}
name="BNA Airport Simulator"
here=$(cd "$(dirname "$0")/../.." && pwd)
work=$(mktemp -d)
mkdir -p "$here/build/game" "$result/Files"
# still pictures do not show when traffic races or stands still
"$godot" --headless --path "$here" --script res://tests/play_motion.gd 2>/dev/null | grep -E "^(ok|FAIL|motion)" | tee "$work/motion" || true
grep -q "^motion: 0 failed" "$work/motion" || { echo "Something moves at the wrong speed."; exit 1; }
"$godot" --headless --path "$here" --export-release "Game" "$work/$name.exe" 2>&1 | grep -E "ERROR|WARNING" || true
[ -s "$work/$name.exe" ] && [ -s "$work/$name.pck" ] || { echo "The export failed."; exit 1; }
ls -l "$work"
(cd "$work" && zip -q -6 game.zip "$name.exe" "$name.pck")
split -b 24000000 -d -a 2 --numeric-suffixes=1 "$work/game.zip" "$result/Files/game."
size=$(stat -c %s "$work/game.zip")
parts=$(cd "$result/Files" && ls game.* | sed 's/.*/"%HERE%Files\\&"/' | paste -sd+)
sed -e "s/@VERSION@/$version/g" -e "s/@SIZE@/$size/g" -e "s|@PARTS@|${parts//\\/\\\\}|" "$here/tools/deliver/Play.cmd" | sed 's/\r*$/\r/' > "$result/Play $version.cmd"
rm -rf "$work"
ls -l "$result" "$result/Files" | awk '{print $5, $9, $10, $11}'
