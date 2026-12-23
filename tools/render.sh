#!/bin/sh
# Draws on a machine without a screen or graphics chip. Slow, because the processor does all the drawing.
# usage: tools/render.sh <width>x<height> <scene> [arguments for the scene after --]
size=$1; scene=$2; shift 2
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
exec xvfb-run -a -s "-screen 0 ${size}x24" "${GODOT:-/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64}" \
	--path "$(dirname "$0")/.." --rendering-driver vulkan --windowed --resolution "$size" "$scene" -- "$@"
