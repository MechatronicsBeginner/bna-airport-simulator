"""Writes Godot's import settings for the large pictures, so that every machine imports them the same way.

Run: python import_settings.py REPOSITORY, then let Godot import. Pictures that have settings already keep them.
"""
import sys
from pathlib import Path

ASSETS = Path(sys.argv[1]) / "assets"
# kind: compression (0 lossless, 2 for the graphics chip), high quality, normal map (1 yes, 2 no)
KINDS = {"color": (2, False, 2), "relief": (2, False, 1), "map": (0, False, 2), "paint": (2, True, 2), "shares": (2, True, 2)}


def kind_of(path):
    if path.name in ("ground.png", "road_map.png", "grass.png"):
        return "map"
    if path.name == "puddles.png":
        return "shares"
    # the trees keep three directions and shade in one picture, which a normal map has no room for
    if "relief" in path.stem and "trees" not in path.parts:
        return "relief"
    return "paint" if "aircraft" in path.parts or "wear" in path.stem else "color"


# the finished models of tools/workshop have settings of their own
for picture in sorted(p for p in ASSETS.rglob("*") if p.suffix in (".png", ".jpg") and "kit" not in p.parts):
    mode, fine, normal = KINDS[kind_of(picture)]
    place = "res://" + picture.relative_to(sys.argv[1]).as_posix()
    file = Path(str(picture) + ".import")
    text = f"""[remap]

importer="texture"
type="CompressedTexture2D"

[deps]

source_file="{place}"

[params]

compress/mode={mode}
compress/high_quality={str(fine).lower()}
compress/normal_map={normal}
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit=-1
roughness/mode=1
process/fix_alpha_border=false
process/size_limit=0
detect_3d/compress_to=0
"""
    if not file.exists():
        file.write_text(text)
        print(kind_of(picture), place)
