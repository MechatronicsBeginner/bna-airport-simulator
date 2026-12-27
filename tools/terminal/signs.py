"""The signs on the terminal: a small sheet of printed boards.

Run: python tools/terminal/signs.py REPOSITORY writes assets/buildings/signs.png. `place(name)` tells where a sign is on the sheet.
The words on the blue boards at the curb are read off Peter's night photo; the others are the usual ones.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDE, HIGH = 2048, 512
FONTS = Path(__file__).resolve().parent.parent / "hangar/fonts"
BLUE, PAPER, INK = (18, 58, 128, 255), (240, 242, 242, 255), (44, 46, 50, 255)
# name: lines or words, colour of the letters, colour of the board, width and height on the sheet
SIGNS = {
    "south": ("SOUTH TICKETING / CHECK-IN", PAPER, BLUE, 1000, 92),
    "north": ("NORTH TICKETING / CHECK-IN", PAPER, BLUE, 1000, 92),
    "departures": ("DEPARTURES", PAPER, BLUE, 640, 92),
    "arrivals": ("ARRIVALS", PAPER, BLUE, 640, 92),
    "claim": ("BAGGAGE CLAIM", PAPER, BLUE, 640, 92),
    "gates": ("ALL GATES", PAPER, BLUE, 640, 92),
    "airport": ("NASHVILLE INTERNATIONAL AIRPORT", INK, None, 1400, 92),
    "door_1": ("1", PAPER, BLUE, 92, 92), "door_2": ("2", PAPER, BLUE, 92, 92), "door_3": ("3", PAPER, BLUE, 92, 92),
    "door_4": ("4", PAPER, BLUE, 92, 92), "door_5": ("5", PAPER, BLUE, 92, 92), "door_6": ("6", PAPER, BLUE, 92, 92),
}
# the gates of the satellite: white letters on the panels
SIGNS.update({f"gate_C{k}": (f"C{k}", PAPER, None, 190 if k < 10 else 250, 110) for k in range(4, 12)})
GAP = 8


def _layout():
    places, x, y = {}, GAP, GAP
    for name, (_, _, _, wide, high) in SIGNS.items():
        if x + wide + GAP > WIDE:
            x, y = GAP, y + high + GAP
        places[name] = (x, y, wide, high)
        x += wide + GAP
    return places


PLACES = _layout()


def place(name):
    """Left, top, right and bottom on the sheet (0 to 1, down), and the height over the width."""
    x, y, wide, high = PLACES[name]
    return x / WIDE, y / HIGH, (x + wide) / WIDE, (y + high) / HIGH, high / wide


def main():
    sheet = Image.new("RGBA", (WIDE, HIGH), (*INK[:3], 0))
    for name, (words, ink, board, wide, high) in SIGNS.items():
        x, y = PLACES[name][:2]
        field = Image.new("RGBA", (wide, high), board or (*ink[:3], 0))
        pen = ImageDraw.Draw(field)
        size = high
        while pen.textlength(words, font=ImageFont.truetype(str(FONTS / "FiraSans-SemiBold.ttf"), size)) > wide * 0.92 or size > high * 0.62:
            size -= 1
        pen.text((wide / 2, high / 2), words, ink, ImageFont.truetype(str(FONTS / "FiraSans-SemiBold.ttf"), size), "mm")
        if board:  # the colour goes on past the border, so that the smaller versions of the sheet do not bleed
            sheet.paste(board, (x - 3, y - 3, x + wide + 3, y + high + 3))
        sheet.paste(field, (x, y))
    path = Path(sys.argv[1]) / "assets/buildings/signs.png"
    sheet.save(path)
    print("signs", len(SIGNS), path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
