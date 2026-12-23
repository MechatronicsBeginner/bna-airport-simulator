#!/bin/bash
# Runs test files side by side, one program per file, which is much faster than one after the other.
#   tools/test_side_by_side.sh                 every quick test
#   tools/test_side_by_side.sh milestone_ ops  every file whose name contains "milestone_" or "ops"
G="${G:-/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64}"
cd "$(dirname "$0")/.." || exit 1
filters=("$@")
[ $# -eq 0 ] && filters=(test_)
export ONE_CORE=1 G
files=$(cd tests && for f in "${filters[@]}"; do ls ./*.gd | grep -E '^\./(test|milestone)_' | grep -v test_case | grep -F "$f"; done | sort -u | sed 's#^\./##')
# shellcheck disable=SC2016
echo "$files" | xargs -P "$(nproc)" -I{} bash -c '
	out=$(timeout 280 "$G" --headless --path . --script res://tests/run.gd -- --milestone "{}" 2>&1 | grep -v -E "^Godot Engine|^$")
	echo "$out"
	echo "$out" | grep -q ", 0 failed" || { echo "FAIL  {} did not finish cleanly"; exit 1; }'
