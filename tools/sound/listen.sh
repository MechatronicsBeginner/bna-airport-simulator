#!/bin/sh
# Records what the player would hear of one landing. usage: tools/sound/listen.sh out.wav [at=runway] [see listen.gd]
out=$1; shift
here=$(dirname "$0")/../..
film=$(mktemp --suffix=.avi)
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json xvfb-run -a -s "-screen 0 64x64x24" \
	"${GODOT:-/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64}" --path "$here" --rendering-driver vulkan --windowed --resolution 64x64 \
	--fixed-fps 60 --write-movie "$film" res://tools/sound/listen.tscn -- "$@"
ffmpeg -y -loglevel error -i "$film" -vn "$out"
rm -f "$film"
