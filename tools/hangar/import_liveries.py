"""Writes Godot's import settings for the paint of the airlines, so that every machine imports it the same way.

Run: python import_liveries.py REPOSITORY, then let Godot import. The settings are those of the body's paint beside the model. Pictures that already
have them stay as they are.
"""
import sys
from pathlib import Path

MODEL = Path(sys.argv[1]) / "assets/aircraft/b738"
SETTINGS = (MODEL / "body_color.png.import").read_text().split("[params]")[1]

for picture in sorted((MODEL / "liveries").glob("*/*.png")):
    file = Path(str(picture) + ".import")
    if file.exists() and file.read_text().split("[params]")[1] == SETTINGS:
        continue
    source = picture.relative_to(Path(sys.argv[1])).as_posix()
    file.write_text(f'[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[deps]\n\nsource_file="res://{source}"\n\n[params]{SETTINGS}')
    print(source)
