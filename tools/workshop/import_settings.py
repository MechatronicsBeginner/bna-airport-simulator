"""Writes Godot's import settings for the finished models' pictures and meshes, so that every machine imports them the same way.

Run: python import_settings.py REPOSITORY, then let Godot import. Files that already have these settings stay as they are.
"""
import sys
from pathlib import Path

KIT = Path(sys.argv[1]) / "assets/kit"

PICTURE = """[remap]

importer="{importer}"
type="{type}"

[deps]

source_file="res://assets/kit/{name}"

[params]

compress/mode={mode}
compress/high_quality={fine}
{more}
"""
FLAT = "compress/normal_map=2\ncompress/channel_pack=0\nmipmaps/generate=true\nmipmaps/limit=-1\nroughness/mode=1\n" \
       "process/fix_alpha_border=false\nprocess/size_limit=0\ndetect_3d/compress_to=0"
LAYERS = "compress/channel_pack=0\nmipmaps/generate=true\nmipmaps/limit=-1\nslices/horizontal=1\nslices/vertical=8"

for picture in sorted(KIT.glob("*.png")):
    if picture.name == "detail.png":
        text = PICTURE.format(importer="2d_array_texture", type="CompressedTexture2DArray", name=picture.name, mode=2, fine="true", more=LAYERS)
    else:
        # the shades are read by code, point by point
        plain = picture.name.startswith("shade")
        text = PICTURE.format(importer="texture", type="CompressedTexture2D", name=picture.name, mode=0 if plain else 2, fine="true",
                              more=FLAT.replace("generate=true", "generate=false") if plain else FLAT)
    file = Path(str(picture) + ".import")
    wanted = text.split("[params]")[1].split()
    if not file.exists() or not set(wanted) <= set(file.read_text().split()):
        file.write_text(text)
        print(picture.name)
