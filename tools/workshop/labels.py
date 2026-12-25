"""The sheet of printed labels that all finished models share.

Run: python labels.py REPOSITORY writes assets/kit/labels.png. `place(name)` tells where a label is on the sheet.
New labels go at the end of the list, so that the ones before keep their places and finished models stay right.
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SIZE = 2048
GAP = 8
FONTS = Path(__file__).resolve().parent.parent / "hangar/fonts"
INK = (18, 18, 20, 255)
PAPER = (232, 232, 228, 255)
RED = (176, 22, 20, 255)
YELLOW = (240, 180, 20, 255)
GREEN = (20, 110, 60, 255)
NONE = (0, 0, 0, 0)


def _font(size, wide=True):
    return ImageFont.truetype(str(FONTS / ("FiraSans-SemiBold.ttf" if wide else "BarlowSemiCondensed-SemiBold.ttf")), size)


def _text(wide, high, lines, ink=INK, back=NONE, border=None, wide_font=True, gap=1.12):
    """Lines of text in the middle of a field, as large as they fit."""
    def draw():
        # letters keep their colour where they fade out, or they get a dark rim on the model
        field = Image.new("RGBA", (wide, high), back if back[3] else ink[:3] + (0,))
        pen = ImageDraw.Draw(field)
        edge = 0
        if border:
            edge = max(3, high // 22)
            pen.rounded_rectangle((1, 1, wide - 2, high - 2), high // 12, fill=back, outline=border, width=edge)
        size = 400
        while size > 6:
            font = _font(size, wide_font)
            widths = [pen.textlength(t, font=font) for t in lines]
            if max(widths) < wide - 4 * edge - 6 and size * gap * len(lines) < high - 2 * edge:
                break
            size -= 1
        top = (high - size * gap * len(lines)) / 2
        for k, t in enumerate(lines):
            pen.text((wide / 2, top + size * gap * (k + 0.5)), t, font=font, fill=ink, anchor="mm")
        return field
    return wide, high, draw


def _headed(wide, high, head, lines, color, ink=PAPER):
    """A safety label: a coloured head with a word, and small print below."""
    def draw():
        field = Image.new("RGBA", (wide, high), PAPER)
        pen = ImageDraw.Draw(field)
        split = int(high * 0.36)
        pen.rectangle((0, 0, wide, split), fill=color)
        field.alpha_composite(_text(wide, split, [head], ink)[2](), (0, 0))
        field.alpha_composite(_text(wide - 12, high - split - 6, lines, INK, wide_font=False)[2](), (6, split + 3))
        pen.rectangle((0, 0, wide - 1, high - 1), outline=INK, width=2)
        return field
    return wide, high, draw


def _tape(wide, high, colors, block):
    """Reflecting tape in two colours."""
    def draw():
        field = Image.new("RGBA", (wide, high), colors[0])
        pen = ImageDraw.Draw(field)
        for x in range(0, wide, block * 2):
            pen.rectangle((x + block, 0, x + 2 * block - 1, high), fill=colors[1])
        return field
    return wide, high, draw


def _diamond(size, color, number, sign):
    def draw():
        field = Image.new("RGBA", (size, size), color[:3] + (0,))
        pen = ImageDraw.Draw(field)
        half = size // 2
        pen.polygon([(half, 2), (size - 2, half), (half, size - 2), (2, half)], fill=color)
        pen.line([(half, 10), (size - 10, half), (half, size - 10), (10, half), (half, 10)], fill=PAPER, width=3)
        pen.rectangle((size * 0.22, size * 0.42, size * 0.78, size * 0.60), fill=PAPER)
        pen.text((half, size * 0.51), number, font=_font(int(size * 0.17)), fill=INK, anchor="mm")
        pen.text((half, size * 0.76), sign, font=_font(int(size * 0.13)), fill=PAPER, anchor="mm")
        pen.polygon([(half, size * 0.14), (half + size * 0.07, size * 0.30), (half, size * 0.37), (half - size * 0.07, size * 0.30)], fill=PAPER)
        return field
    return size, size, draw


def _no_smoking(size):
    def draw():
        field = Image.new("RGBA", (size, size), PAPER[:3] + (0,))
        pen = ImageDraw.Draw(field)
        pen.ellipse((2, 2, size - 3, size - 3), fill=PAPER, outline=RED, width=size // 11)
        pen.rectangle((size * 0.24, size * 0.47, size * 0.66, size * 0.55), fill=INK)
        pen.rectangle((size * 0.68, size * 0.47, size * 0.74, size * 0.55), fill=RED)
        pen.line((size * 0.18, size * 0.18, size * 0.82, size * 0.82), fill=RED, width=size // 11)
        return field
    return size, size, draw


def _numbers(prefix, first, step, count=8, wide=192, high=64, ink=INK):
    """Fleet numbers below each other. Each copy of a model shows one of them."""
    def draw():
        field = Image.new("RGBA", (wide, high * count), ink[:3] + (0,))
        for k in range(count):
            field.alpha_composite(_text(wide, high, [f"{prefix}{first + step * k}"], ink)[2](), (0, high * k))
        return field
    return wide, high * count, draw


# name: (width and height in points and how it is drawn, number of copies below each other)
SHEET = {
    "unit_tug": (_numbers("BT ", 207, 6), 8),
    "unit_cart": (_numbers("C ", 1138, 17), 8),
    "unit_belt": (_numbers("BL ", 31, 4), 8),
    "unit_fuel": (_numbers("", 412, 3), 8),
    "unit_catering": (_numbers("K ", 24, 5), 8),
    "unit_power": (_numbers("GP ", 63, 2), 8),
    "unit_pushback": (_numbers("PB ", 11, 3), 8),
    "unit_white": (_numbers("", 518, 7, ink=PAPER), 8),
    "tape_red": (_tape(512, 32, [(170, 20, 18, 255), PAPER], 86), 1),
    "tape_yellow": (_tape(512, 32, [YELLOW, INK], 32), 1),
    "no_riders": (_headed(220, 150, "CAUTION", ["NO RIDERS", "ON DECK OR HITCH"], YELLOW, INK), 1),
    "moving_parts": (_headed(220, 150, "WARNING", ["MOVING BELT", "KEEP HANDS CLEAR"], (225, 110, 20, 255), INK), 1),
    "stand_clear": (_headed(220, 150, "DANGER", ["STAND CLEAR", "WHEN LIFTING"], RED), 1),
    "voltage": (_headed(220, 150, "DANGER", ["400 HZ  115/200 V", "UNPLUG BEFORE MOVING"], RED), 1),
    "diesel": (_text(180, 64, ["DIESEL"], PAPER, GREEN, PAPER), 1),
    "no_smoking": (_no_smoking(120), 1),
    "jet_a": (_text(420, 160, ["JET A"], PAPER, INK, PAPER), 1),
    "placard_1863": (_diamond(200, (178, 24, 22, 255), "1863", "3"), 1),
    "fire": (_text(150, 110, ["FIRE", "EXTINGUISHER"], PAPER, RED, PAPER, False), 1),
    "stop_fuel": (_text(300, 100, ["EMERGENCY", "FUEL SHUTOFF"], PAPER, RED, PAPER, False), 1),
    "speed": (_text(110, 110, ["MAX", "15 MPH"], INK, PAPER, INK, False), 1),
    "tyre": (_text(170, 44, ["80 PSI"], INK), 1),
    "keep_clear": (_text(420, 90, ["KEEP CLEAR"], INK, YELLOW, INK), 1),
    "plate": (_text(140, 90, ["MODEL  SERIAL", "GVW  LBS  KG", "NASHVILLE TN"], (60, 62, 66, 255), (188, 190, 192, 255), (90, 92, 96, 255), False), 1),
}


def _plates(wide, high, count=8):
    """Number plates of cars: made-up numbers on plain blue."""
    def draw():
        field = Image.new("RGBA", (wide, high * count), NONE)
        pen = ImageDraw.Draw(field)
        for k in range(count):
            top = k * high
            pen.rounded_rectangle((1, top + 1, wide - 2, top + high - 2), 6, fill=(28, 52, 104, 255), outline=(210, 214, 220, 255), width=2)
            pen.text((wide / 2, top + high * 0.17), "NASHVILLE", font=_font(int(high * 0.17), False), fill=PAPER, anchor="mm")
            number = "ABKMRTVX"[k] + "CDFHJLNP"[k * 3 % 8] + "GSUWYZEQ"[k * 5 % 8] + " " + str(1207 + 877 * k)
            pen.text((wide / 2, top + high * 0.60), number, font=_font(int(high * 0.40)), fill=PAPER, anchor="mm")
        return field
    return wide, high * count, draw


def _company(wide, high, name, small, color):
    """A made-up company: its name, a small line below it and a swoosh."""
    def draw():
        field = Image.new("RGBA", (wide, high), color[:3] + (0,))
        pen = ImageDraw.Draw(field)
        pen.text((wide * 0.5, high * 0.36), name, font=_font(int(high * 0.50)), fill=color, anchor="mm")
        pen.text((wide * 0.5, high * 0.80), small, font=_font(int(high * 0.20), False), fill=(90, 92, 96, 255), anchor="mm")
        pen.rectangle((wide * 0.04, high * 0.655, wide * 0.96, high * 0.685), fill=color)
        return field
    return wide, high, draw


SHEET |= {
    "catering_name": (_company(1000, 230, "MUSIC CITY", "AIRLINE CATERING  ·  NASHVILLE", (24, 60, 120, 255)), 1),
    "fuel_name": (_company(700, 160, "CUMBERLAND", "AVIATION FUEL", (150, 26, 24, 255)), 1),
    "flammable": (_text(600, 90, ["FLAMMABLE"], RED), 1),
    "no_smoking_text": (_text(420, 70, ["NO SMOKING WITHIN 50 FT"], RED, NONE, None, False), 1),
    "no_step": (_text(160, 60, ["NO STEP"], RED), 1),
    "hot": (_headed(220, 150, "CAUTION", ["HOT SURFACE", "DO NOT TOUCH"], YELLOW, INK), 1),
    "hz400": (_text(240, 80, ["90 KVA  400 HZ"], PAPER, INK, PAPER, False), 1),
    "volts28": (_text(200, 80, ["28.5 V DC"], PAPER, INK, PAPER, False), 1),
    "clearance": (_text(260, 80, ["CLEARANCE 12 FT 2 IN"], INK, YELLOW, INK, False), 1),
    "bypass": (_headed(220, 150, "NOTICE", ["INSERT STEERING", "BYPASS PIN"], (24, 70, 150, 255)), 1),
    "tow_limit": (_text(240, 110, ["DRAWBAR PULL", "35,000 LB"], PAPER, INK, PAPER, False), 1),
    "hydraulic": (_text(200, 60, ["HYDRAULIC OIL"], INK, YELLOW, INK, False), 1),
    "arrow": (_text(120, 60, ["LIFT >"], INK, NONE, None, False), 1),
    "keep_back": (_text(420, 110, ["CAUTION", "FREQUENT STOPS"], INK, YELLOW, INK), 1),
    "staff_only": (_headed(260, 170, "RESTRICTED", ["AUTHORIZED", "PERSONNEL ONLY"], (178, 24, 28, 255)), 1),
    "bus_name": (_text(900, 64, ["NASHVILLE INTERNATIONAL AIRPORT"], INK, NONE, None, False), 1),
    "bus_line": (_text(900, 64, ["CONCOURSE C  <  >  SATELLITE  C4 - C11"], INK, NONE, None, False), 1),
    "bus_sign": (_text(640, 72, ["SATELLITE  C4-C11"], (255, 150, 20, 255), (6, 6, 7, 255), None, False), 1),
    "unit_bus": (_numbers("", 2701, 1), 8),
    "electric": (_text(300, 60, ["100% ELECTRIC"], (18, 105, 62, 255)), 1),
    "bus_type": (_text(320, 56, ["COBUS 2700S"], INK), 1),
    "door_hands": (_headed(220, 150, "CAUTION", ["STAND CLEAR", "OF THE DOORS"], YELLOW, INK), 1),
    "gates_satellite": (_text(700, 64, ["BUS TO GATES  C4 - C11"], (244, 244, 240, 255), NONE, None, False), 1),
    "gates_main": (_text(700, 64, ["CONCOURSE C   |   BAGGAGE CLAIM"], (244, 244, 240, 255), NONE, None, False), 1),
    "bus_station": (_text(700, 60, ["SATELLITE SHUTTLE STATION"], (40, 44, 48, 255), NONE, None, False), 1),
}


SHEET |= {
    "fire_name": (_text(560, 62, ["AIRPORT FIRE RESCUE"], (176, 20, 18, 255)), 1),
    "unit_fire": (_numbers("RESCUE ", 1, 1, 3, 176, 48), 3),
    "crew_name": (_text(330, 44, ["CREW TRANSPORT"], (24, 60, 120, 255)), 1),
    "ops_name": (_text(380, 44, ["AIRPORT OPERATIONS"], (24, 60, 120, 255)), 1),
    "lavatory_name": (_text(300, 42, ["LAVATORY SERVICE"], INK), 1),
    "deice_name": (_text(300, 64, ["DEICING FLUID", "TYPE I  PROPYLENE GLYCOL"], INK, NONE, None, False), 1),
    "shuttle_name": (_text(420, 52, ["PARKING SHUTTLE"], (244, 244, 240, 255)), 1),
    "shuttle_sign": (_text(260, 52, ["TERMINAL"], (255, 150, 20, 255), (6, 6, 7, 255), None, False), 1),
    "number_plate": (_plates(112, 56, 6), 6),
}


GOLD = (228, 172, 62, 255)
NAVY = (36, 74, 128, 255)


def _drawn(wide, high, ink, draw):
    """A shape that `draw` puts on a mask four times as large, which leaves smooth edges when it is made small."""
    mask = Image.new("L", (wide * 4, high * 4), 0)
    draw(ImageDraw.Draw(mask), mask)
    layer = Image.new("RGBA", (wide, high), ink)
    layer.putalpha(mask.resize((wide, high), Image.LANCZOS))
    return layer


# the airport's letters, measured in a flattened picture of a bus: 400 points a metre, letters 204 points high
LETTERS = (48, 252)


def _airport_letters(wide, letters, box):
    """BNA as on its buses: a gold B of two open loops, blue or white N and A; with the full name behind a slash if the box reaches there."""
    x0, y0, x1, y1 = box
    scale = wide / (x1 - x0)
    high = round((y1 - y0) * scale)

    def draw():
        def at(x, y):
            return (x - x0) * scale * 4, (y - y0) * scale * 4

        def shape(*points):
            return lambda pen, _mask: pen.polygon([at(*p) for p in points], fill=255)

        def loops(pen, _mask):
            for left, right, top, foot in ((60, 236, 48, 138), (62, 247, 157, 252)):
                for inset, fill in ((0, 255), (18, 0)):
                    a, b, c, d = left + inset, right - inset, top + inset, foot - inset
                    r = (d - c) / 2
                    bow = [(b - r + math.cos(t) * r, c + r + math.sin(t) * r) for t in (math.pi * (k / 24 - 0.5) for k in range(25))]
                    pen.polygon([at(*p) for p in ((a, c), *bow, (a, d))], fill=fill)
            # where their round ends meet, the loops run into each other
            pen.polygon([at(*p) for p in ((192, 122), (226, 112), (238, 184), (200, 173))], fill=255)
        field = Image.new("RGBA", (wide, high), letters[:3] + (0,))
        field.alpha_composite(_drawn(wide, high, GOLD, loops))
        for points in (((265, 252), (265, 52), (300, 52), (430, 205), (430, 52), (460, 52), (460, 252), (427, 252), (295, 97), (295, 252)),
                       ((480, 252), (572, 52), (610, 52), (701, 252), (668, 252), (644, 197), (536, 197), (512, 252)),
                       ):
            field.alpha_composite(_drawn(wide, high, letters, shape(*points)))
        hole = _drawn(wide, high, letters, shape((546, 173), (590, 73), (634, 173)))
        field.putalpha(ImageChops.subtract(field.getchannel("A"), hole.getchannel("A")))
        if x1 > 800:
            field.alpha_composite(_drawn(wide, high, GOLD, shape((674, 28), (687, 28), (802, 270), (789, 270))))
            for word, x, foot in (("Nashville", 787, 103), ("International", 823, 178), ("Airport", 862, 250)):
                field.alpha_composite(_drawn(wide, high, letters, _thin(word, *at(x, foot), 73 * scale * 4)))
        return field
    return wide, high, draw


def _thin(word, x, foot, size):
    """A word a little lighter than the only fitting typeface at hand."""
    def draw(pen, mask):
        pen.text((x, foot), word, font=_font(round(size)), fill=255, anchor="ls")
        mask.paste(mask.filter(ImageFilter.MinFilter(3)))
    return draw


def _abm(wide, high):
    """The company that runs the buses: slanted, wide blue letters under an orange ball."""
    blue = (30, 84, 160, 255)

    def letters(pen, mask):
        font = ImageFont.truetype(str(FONTS / "FiraSans-ExtraBold.ttf"), 800)
        x0, y0, x1, y1 = pen.textbbox((0, 0), "ABM", font=font)
        word = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(word).text((-x0, -y0), "ABM", font=font, fill=255)
        tall, lean = round(mask.height * 0.585), 0.17
        body = Image.new("L", mask.size, 0)
        body.paste(word.resize((round(mask.width * 0.985 - tall * lean), tall), Image.LANCZOS), (0, mask.height - tall - 8))
        # leaning letters: every row is moved to the right by its height over the foot
        mask.paste(body.transform(mask.size, Image.AFFINE, (1, lean, -lean * (mask.height - 8), 0, 1, 0), Image.BICUBIC))

    def ball(pen, mask):
        x, y, r = mask.width * 0.79, mask.height * 0.185, mask.height * 0.155
        pen.ellipse((x - r, y - r, x + r, y + r), fill=255)

    def draw():
        field = Image.new("RGBA", (wide, high), blue[:3] + (0,))
        field.alpha_composite(_drawn(wide, high, blue, letters))
        field.alpha_composite(_drawn(wide, high, (228, 112, 32, 255), ball))
        return field
    return wide, high, draw


def _maker(wide, high, ink=PAPER, behind=(12, 12, 14, 255)):
    """The maker's name and its small square sign."""
    def draw():
        field = Image.new("RGBA", (wide, high), ink[:3] + (0,))
        pen = ImageDraw.Draw(field)
        size = 300
        while pen.textlength("COBUS", font=_font(size)) > wide - high * 1.10 or size * 0.72 > high * 0.80:
            size -= 1
        pen.text((2, high * 0.52), "COBUS", font=_font(size), fill=ink, anchor="lm")
        x, y, a = wide - high * 0.80, high * 0.17, high * 0.68
        pen.line([(x, y), (x, y + a), (x + a, y + a)], fill=ink, width=round(high * 0.13))
        pen.rectangle((x + a * 0.42, y, x + a, y + a * 0.58), fill=ink)
        pen.rectangle((x + a * 0.60, y + a * 0.18, x + a * 0.82, y + a * 0.40), fill=behind)
        return field
    return wide, high, draw


def _warning_tape(wide, high):
    """Two slanting red bars in a white field with a thin edge, as on the corners of long vehicles."""
    def draw():
        field = Image.new("RGBA", (wide, high), PAPER)
        pen = ImageDraw.Draw(field)
        for k in range(2):
            x = wide * (0.10 + 0.46 * k)
            pen.polygon([(x, high * 0.88), (x + wide * 0.20, high * 0.12), (x + wide * 0.40, high * 0.12), (x + wide * 0.20, high * 0.88)], fill=(178, 26, 26, 255))
        pen.rectangle((0, 0, wide - 1, high - 1), outline=(126, 60, 60, 255), width=2)
        return field
    return wide, high, draw


# the airport's own buses, after pictures of numbers 03 and 09
SHEET |= {
    "unit_shuttle": (_numbers("0", 2, 1, 8, 84, 46), 8),
    "shuttle_bna": (_airport_letters(960, NAVY, (50, 24, 1370, 274)), 1),
    "shuttle_abm": (_abm(420, 180), 1),
    "shuttle_front": (_airport_letters(330, (238, 238, 236, 255), (54, 42, 707, 258)), 1),
    "shuttle_maker": (_maker(320, 74), 1),
    "shuttle_type": (_text(330, 46, ["e.COBUS 2700S"], PAPER), 1),
    "shuttle_stripes": (_warning_tape(170, 62), 1),
    "shuttle_badge": (_maker(170, 38, INK, (180, 182, 184, 255)), 1),
}


def _layout():
    """Rows from the top. What comes after the last row goes into the room that the rows left free, so nothing before it moves."""
    places, x, y, row = {}, GAP, GAP, 0
    free = Image.new("L", (SIZE, SIZE), 255)
    for name, ((wide, high, _), _count) in SHEET.items():
        if x + wide + GAP > SIZE:
            x, y, row = GAP, y + row + GAP, 0
        if y + max(row, high) + GAP <= SIZE and not any(n in places for n in LATER):
            places[name] = (x, y, wide, high)
            x, row = x + wide + GAP, max(row, high)
        else:
            places[name] = (*_gap(free, wide, high), wide, high)
        left, top = places[name][:2]
        free.paste(0, (left - GAP, top - GAP, left + wide + GAP, top + high + GAP))
    return places


def _gap(free, wide, high):
    """The first free spot of that size, from the top."""
    for top in range(GAP, SIZE - high - GAP, 4):
        left = GAP
        while left + wide + GAP <= SIZE:
            box = free.crop((left, top, left + wide, top + high)).point(lambda v: 255 - v).getbbox()
            if box is None:
                return left, top
            left += (box[2] + 3) // 4 * 4
    raise ValueError("the label sheet is full")


# these came when the rows were full
LATER = ("bus_name", "fire_name")
PLACES = _layout()


def place(name):
    """The label's corners on the sheet (0 to 1, y down), its height over its width, how many versions lie below it."""
    x, y, wide, high = PLACES[name]
    count = SHEET[name][1]
    high /= count
    return x / SIZE, y / SIZE, (x + wide) / SIZE, (y + high) / SIZE, high / wide, count


def main():
    sheet = Image.new("RGBA", (SIZE, SIZE), (128, 128, 128, 0))
    for name, (x, y, wide, high) in PLACES.items():
        drawn = SHEET[name][0][2]()
        # the colour goes on past the border, so that smaller versions of the sheet do not bleed
        sheet.paste(drawn.resize((wide + 6, high + 6)), (x - 3, y - 3))
        sheet.paste(drawn, (x, y))
    folder = Path(sys.argv[1]) / "assets/kit"
    folder.mkdir(parents=True, exist_ok=True)
    sheet.save(folder / "labels.png")
    print("labels", len(SHEET))


if __name__ == "__main__":
    main()
