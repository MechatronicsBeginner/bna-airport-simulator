# shot.sh FOLDER SIZE NOW "eyes in s,y,h" [more]
cd /home/user/wt/living
EYES=$(python3 /tmp/work/v4/sat/eyes.py "$4")
mkdir -p "$1"
time tools/render.sh "$2" res://tools/look/field.tscn grass=0 near=1 level=1 now="$3" "eyes=$EYES" out="$1" ${@:5}
echo DONE
