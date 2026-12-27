"""Draws the pictures that cover the 737-800: colour, roughness and metal, and surface relief.

Shapes are drawn in metres on the aircraft and then sampled with exact area averages, so edges stay clean.
Run: python paint.py OUT_FOLDER [LIVERY] [body] [tail] [pod] [wing] [spinner]
Without a livery it draws the pictures that lie beside the model, which wear Delta's colours. With another one from liveries.py it draws only the
colours of body, tail and pod, half as large, because roughness and relief are the same for all airlines.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, zoom

import b738 as ac
import b738_wing as wing
from doors import CARGO, CORNER, DOORS
from liveries import LIVERIES, NAVY, WHITE

Image.MAX_IMAGE_PIXELS = None
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
OWN = "delta"
NAME = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] in LIVERIES else OWN
LIVERY = LIVERIES[NAME]
GAP, SEAL, FRAME = (62, 64, 68), (40, 41, 43), (150, 153, 157)
GLASS = (10, 11, 13)
rng = np.random.default_rng(737)


def noise(shape, cell, seed):
    """Soft cloudy noise from -1 to 1."""
    small = np.random.default_rng(seed).normal(size=(max(2, int(shape[0] / cell[0]) + 3), max(2, int(shape[1] / cell[1]) + 3)))
    big = zoom(small, (shape[0] / (small.shape[0] - 2), shape[1] / (small.shape[1] - 2)), order=3)[: shape[0], : shape[1]]
    return np.clip(big / 2.2, -1, 1).astype(np.float32)


class Sheet:
    """A drawing in metres: x to the right, y up."""

    def __init__(self, x0, x1, y0, y1, scale, mirrored=False):
        self.x0, self.y1, self.s, self.mirrored = x0, y1, scale, mirrored
        self.size = (int(round((x1 - x0) * scale)), int(round((y1 - y0) * scale)))
        self.layers = {"paint": Image.new("RGB", self.size, WHITE)}
        for name in ("cut", "glass", "rough", "metal", "raise"):
            self.layers[name] = Image.new("L", self.size, 0)
        self.pens = {k: ImageDraw.Draw(v) for k, v in self.layers.items()}

    def px(self, points):
        return [((x - self.x0) * self.s, (self.y1 - y) * self.s) for x, y in points]

    def area(self, layer, points, value):
        self.pens[layer].polygon(self.px(points), fill=value)

    def line(self, layer, points, width, value):
        self.pens[layer].line(self.px(points), fill=value, width=max(1, int(round(width * self.s))), joint="curve")

    def box(self, layer, x0, y0, x1, y1, radius, value, width=None):
        a, b = self.px([(x0, y1), (x1, y0)])
        if width is None:
            self.pens[layer].rounded_rectangle([a, b], radius * self.s, fill=value)
        else:
            self.pens[layer].rounded_rectangle([a, b], radius * self.s, outline=value, width=max(1, int(round(width * self.s))))

    def dot(self, layer, x, y, r, value):
        a, b = self.px([(x - r, y + r), (x + r, y - r)])
        self.pens[layer].ellipse([a, b], fill=value)

    def text(self, words, x, y, height, color, font="FiraSans-SemiBold", spacing=0.0, stretch=1.0, layer="paint", center=False):
        """Capital letters `height` metres tall, starting at x with their foot on y."""
        face = ImageFont.truetype(f"fonts/{font}.ttf", 400)
        box = face.getbbox("H")
        k = height * self.s / (box[3] - box[1])
        widths = [face.getlength(c) * k * stretch + spacing * self.s for c in words]
        total = (sum(widths) - spacing * self.s) / self.s
        if center:
            x -= total / 2
        at = 0.0
        for c, w in zip(words, widths):
            glyph = Image.new("L", (int(face.getlength(c)) + 60, 640), 0)
            ImageDraw.Draw(glyph).text((30, 40), c, font=face, fill=255)
            glyph = glyph.resize((max(1, int(glyph.width * k * stretch)), max(1, int(glyph.height * k))), Image.LANCZOS)
            left = x + at / self.s if not self.mirrored else x + total - (at + w - spacing * self.s) / self.s
            if self.mirrored:
                glyph = glyph.transpose(Image.FLIP_LEFT_RIGHT)
            spot = self.px([(left, y)])[0]
            corner = (int(round(spot[0] - 30 * k * stretch)), int(round(spot[1] - (40 + box[3]) * k)))
            self.layers[layer].paste(color, corner, glyph)
            at += w
        return total

    def words(self, words, x0, x1, y, height, color, font, spread=0.0, layer="paint"):
        """The same from x0 to x1: the letters get wider or narrower until they fit. With `spread` they are that much wider than usual, and the gaps fit."""
        face = ImageFont.truetype(f"fonts/{font}.ttf", 400)
        box = face.getbbox("H")
        long = sum(face.getlength(c) for c in words) * height / (box[3] - box[1])
        if spread:
            self.text(words, x0, y, height, color, font, (x1 - x0 - long * spread) / (len(words) - 1), spread, layer)
        else:
            self.text(words, x0, y, height, color, font, 0.0, (x1 - x0) / long, layer)

    def letter(self, letter, x, y, height, turn, color, font):
        """One capital letter with its middle at x and y, turned to the left by `turn` degrees for whoever reads it."""
        face = ImageFont.truetype(f"fonts/{font}.ttf", 400)
        box = face.getbbox(letter)
        glyph = Image.new("L", (1000, 1000), 0)
        ImageDraw.Draw(glyph).text((500 - (box[0] + box[2]) / 2, 500 - (box[1] + box[3]) / 2), letter, font=face, fill=255)
        capital = face.getbbox("H")
        size = int(1000 * height * self.s / (capital[3] - capital[1]))
        glyph = glyph.rotate(turn, Image.BICUBIC).resize((size, size), Image.LANCZOS)
        if self.mirrored:
            glyph = glyph.transpose(Image.FLIP_LEFT_RIGHT)
        spot = self.px([(x, y)])[0]
        self.layers["paint"].paste(color, (int(round(spot[0] - size / 2)), int(round(spot[1] - size / 2))), glyph)

    def fade(self, stops, shape):
        """Fills a shape with paint that changes with the height. `stops` are heights with their colours from the top down, `shape` is a list of corners
        or a function that draws on the layer whose name it gets."""
        self.layers["mask"] = Image.new("L", self.size, 0)
        self.pens["mask"] = ImageDraw.Draw(self.layers["mask"])
        if callable(shape):
            shape("mask")
        else:
            self.area("mask", shape, 255)
        mask = self.layers.pop("mask")
        del self.pens["mask"]
        box = mask.getbbox()
        if box is None:
            return
        down = (np.arange(box[1], box[3]) + 0.5) / self.s - self.y1
        rows = np.stack([np.interp(down, [-y for y, _ in stops], [color[i] for _, color in stops]) for i in range(3)], -1)
        strip = Image.fromarray(np.round(rows).astype(np.uint8)[:, None]).resize((box[2] - box[0], box[3] - box[1]), Image.NEAREST)
        self.layers["paint"].paste(strip, box[:2], mask.crop(box))


def save(name, array):
    if NAME != OWN:
        if not name.endswith("_color"):
            return
        array = array.reshape(array.shape[0] // 2, 2, array.shape[1] // 2, 2, -1).mean((1, 3))
    Image.fromarray(np.clip(array + 0.5, 0, 255).astype(np.uint8)).save(f"{OUT}/{name}.png", compress_level=4)
    print("wrote", name, array.shape)


def relief(height, du, dv, amount=1.0):
    """Tangent-space normals from a height field in metres. Rows run downward in the picture."""
    gu = np.gradient(height, axis=1) / du
    gv = np.gradient(height, axis=0) / dv
    n = np.stack([-gu * amount, gv * amount, np.ones_like(gu)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def pack(normal):
    return normal * 127.5 + 127.5


# ---------------------------------------------------------------- body
W, H = 8192, 2048
LONG = ac.TAIL - ac.NOSE
OVER = 3
RADOME = -18.62


def draw_side(side):
    left = side > 0
    s = Sheet(ac.NOSE, ac.TAIL, -1.75, 2.85, W / LONG * OVER, not left)
    s.area("paint", [(-20, -2), (20, -2), (20, 3), (-20, 3)], LIVERY.body)
    LIVERY.draw_body(s, left)
    # doors and exits with their contrasting outline
    for kind, x0, y0, x1, y1 in DOORS:
        r = CORNER["door"] if kind == "door" else 0.10
        s.box("paint", x0 - 0.055, y0 - 0.055, x1 + 0.055, y1 + 0.055, r + 0.05, LIVERY.outline, 0.05)
        s.box("paint", x0, y0, x1, y1, r, GAP, 0.010)
        s.box("cut", x0, y0, x1, y1, r, 255, 0.012)
        if kind == "door":
            m = (x0 + x1) / 2
            s.box("paint", m - 0.07, y0 + 1.04, m + 0.07, y0 + 1.26, 0.06, SEAL)
            s.box("glass", m - 0.055, y0 + 1.055, m + 0.055, y0 + 1.245, 0.05, 255)
            s.box("cut", m - 0.13, y0 + 0.80, m + 0.30, y0 + 0.94, 0.03, 150)
            s.box("paint", m - 0.13, y0 + 0.80, m + 0.30, y0 + 0.94, 0.03, (205, 207, 210))
            s.box("paint", m - 0.10, y0 + 0.845, m + 0.22, y0 + 0.895, 0.02, (150, 152, 156))
            s.text("EXIT", m - 0.16, y0 + 1.40, 0.045, LIVERY.note, font="BarlowSemiCondensed-SemiBold", spacing=0.01)
            for q in (0.32, 1.30):
                s.box("raise", x0 - 0.10, y0 + q, x0 + 0.06, y0 + q + 0.07, 0.02, 200)
            s.box("paint", x0 - 0.02, y0 - 0.155, x1 + 0.02, y0 - 0.085, 0.01, (120, 122, 126))
    if not left:
        for x0, y0, x1, y1 in CARGO:
            s.box("paint", x0, y0, x1, y1, CORNER["cargo"], GAP, 0.010)
            s.box("cut", x0, y0, x1, y1, CORNER["cargo"], 255, 0.012)
            s.box("cut", (x0 + x1) / 2 - 0.12, y0 + 0.10, (x0 + x1) / 2 + 0.12, y0 + 0.22, 0.02, 150)
    # cabin windows, some with their blinds partly down
    shade = np.random.default_rng(5 if left else 6)
    for x in ac.SHAPES["windows"]:
        if any(x0 - 0.25 < x < x1 + 0.25 for kind, x0, _, x1, _ in DOORS if kind == "door"):
            continue
        y = 1.068
        s.box("paint", x - 0.158, y - 0.205, x + 0.158, y + 0.205, 0.125, FRAME)
        s.box("raise", x - 0.158, y - 0.205, x + 0.158, y + 0.205, 0.125, 90)
        s.box("paint", x - 0.128, y - 0.175, x + 0.128, y + 0.175, 0.10, SEAL)
        s.box("cut", x - 0.128, y - 0.175, x + 0.128, y + 0.175, 0.10, 220)
        s.box("glass", x - 0.118, y - 0.165, x + 0.118, y + 0.165, 0.092, 255)
        s.box("paint", x - 0.118, y - 0.165, x + 0.118, y + 0.165, 0.092, GLASS)
        if shade.random() < 0.34:
            low = y + 0.165 - 0.33 * shade.choice([0.35, 0.5, 0.75, 1.0], p=[0.3, 0.3, 0.2, 0.2])
            s.box("paint", x - 0.112, low, x + 0.112, y + 0.160, 0.086, (118, 116, 110))
    LIVERY.finish_body(s, left)
    # small service panels, static ports and probes
    for x, y, w, h in ((-17.0, -0.35, 0.20, 0.30), (-13.2, -0.62, 0.30, 0.22), (-8.1, -0.75, 0.26, 0.20), (4.9, -0.70, 0.26, 0.24), (9.6, -0.25, 0.30, 0.26), (13.4, 0.35, 0.40, 0.30), (14.9, 0.75, 0.50, 0.32), (-12.0, 0.16, 0.16, 0.16)):
        s.box("cut", x, y, x + w, y + h, 0.03, 150, 0.008)
    for x, y in ((-12.9, -0.30), (-12.9, -0.42)):
        s.dot("paint", x, y, 0.035, (120, 122, 126))
        s.dot("paint", x, y, 0.010, (20, 20, 20))
        s.dot("metal", x, y, 0.035, 200)
    # rain gutters over the doors
    for x0, x1, y in ((-15.35, -13.95, 1.98), (11.4, 12.8, 1.90)):
        s.line("raise", [(x0, y - 0.04), ((x0 + x1) / 2, y), (x1, y - 0.04)], 0.02, 255)
    return s


def unwrap(sheets, u0, u1):
    """Area averages of both side drawings for picture columns u0 to u1."""
    x = ac.NOSE + (np.arange(u0, u1) + 0.5) / W * LONG
    t = np.arange(H + 1) / H * 2 * np.pi - np.pi
    r = ac.body_radius(x[None], t[:, None]) + np.maximum(ac.bulge_lift(x[None], t[:, None]), 0)
    up = ac.axis(x)[None] + r * np.cos(t[:, None])
    out = {}
    for side in (1, -1):
        s = sheets[side]
        rows = (s.y1 - up) * s.s
        a, b = np.minimum(rows[:-1], rows[1:]), np.maximum(rows[:-1], rows[1:])
        thin = np.maximum(1.0 - (b - a), 0) / 2
        a, b = np.clip(a - thin, 0, s.size[1] - 1.001), np.clip(b + thin, 0, s.size[1] - 0.001)
        pick = slice(H // 2, H) if side > 0 else slice(0, H // 2)
        for name, layer in s.layers.items():
            block = np.asarray(layer.crop((u0 * OVER, 0, u1 * OVER, s.size[1]))).astype(np.float32)
            block = block.reshape(s.size[1], u1 - u0, OVER, -1).mean(2)
            total = np.concatenate([np.zeros((1,) + block.shape[1:], np.float32), np.cumsum(block, 0, dtype=np.float64).astype(np.float64)])

            def at(q):
                i = np.floor(q).astype(int)
                f = (q - i)[..., None]
                j = np.arange(u1 - u0)[None]
                return total[i, j] * (1 - f) + total[i + 1, j] * f
            value = (at(b[pick]) - at(a[pick])) / (b - a)[pick][..., None]
            out.setdefault(name, np.zeros((H, u1 - u0, block.shape[2]), np.float32))[pick] = value
    return out


def body_pictures():
    sheets = {side: draw_side(side) for side in (1, -1)}
    parts = [unwrap(sheets, u, min(u + 512, W)) for u in range(0, W, 512)]
    layer = {k: np.concatenate([p[k] for p in parts], 1) for k in parts[0]}
    del parts, sheets
    paint, cut, glass, raised, metal = layer["paint"], layer["cut"][..., 0] / 255, layer["glass"][..., 0] / 255, layer["raise"][..., 0] / 255, layer["metal"][..., 0] / 255
    # things that follow the skin: joints between body sections, long lap joints, cockpit windows
    k = 2
    flat = {n: Image.new("L", (W * k, H * k), 0) for n in ("cut", "glass", "seal", "frame")}
    pen = {n: ImageDraw.Draw(v) for n, v in flat.items()}

    def spot(x, t):
        return ((x - ac.NOSE) / LONG * W * k, (t + np.pi) / (2 * np.pi) * H * k)
    for x in (-18.62, -16.9, -15.6, -12.35, -8.45, -5.2, -0.45, 1.9, 4.7, 8.6, 11.1, 13.2, 14.6, 16.6):
        pen["cut"].line([spot(x, -np.pi), spot(x, np.pi)], fill=150, width=2)
    for t in (0.42, 0.98, 1.34, 1.92, 2.45, 2.86):
        for sign in (-1, 1):
            pen["cut"].line([spot(-15.6, sign * t), spot(13.2, sign * t)], fill=95, width=2)
    # the radome's joint, and the strips on it that lead lightning away from the radar
    pen["cut"].line([spot(RADOME, -np.pi), spot(RADOME, np.pi)], fill=255, width=5)
    strips = Image.new("L", (W * k, H * k), 0)
    along = np.linspace(ac.NOSE + 0.30, RADOME - 0.03, 30)
    for turn in (np.arange(8) + 0.5) * np.pi / 4 - np.pi:
        half = 0.0065 / np.maximum(ac.body_radius(along, np.full(30, turn)), 0.05)
        edge = [spot(a, turn - b) for a, b in zip(along, half)] + [spot(a, turn + b) for a, b in zip(along[::-1], half[::-1])]
        ImageDraw.Draw(strips).polygon(edge, fill=255)
    strips = np.asarray(strips.resize((W, H), Image.BOX)).astype(np.float32) / 255
    windows = []
    for corners in ac.SHAPES["panes"]:
        corners = np.array(corners, float)
        dense = np.concatenate([corners[i - 1] + (corners[i] - corners[i - 1]) * np.linspace(0, 1, 12, endpoint=False)[:, None] for i in range(len(corners))])
        t = np.arctan2(dense[:, 2], dense[:, 1] - ac.axis(dense[:, 0]))
        shape = [spot(a, b) for a, b in zip(dense[:, 0], t)]
        middle = corners.mean(0)
        normal = np.linalg.svd(corners - middle)[2][2]
        normal *= np.sign(normal @ (middle - [middle[0] + 0.6, ac.axis(middle[0]), 0]))
        windows.append((shape, normal))
        pen["seal"].line(shape + shape[:2], fill=255, width=int(0.075 / LONG * W * k * 1.0) + 8, joint="curve")
    for shape, _ in windows:
        pen["frame"].line(shape + shape[:2], fill=255, width=int(0.12 / LONG * W * k) + 6, joint="curve")
    for shape, _ in windows:
        pen["glass"].polygon(shape, fill=255)
    flat = {n: np.asarray(v.resize((W, H), Image.BOX)).astype(np.float32) / 255 for n, v in flat.items()}
    mix = lambda base, color, a: base * (1 - a[..., None]) + np.array(color, np.float32) * a[..., None]  # noqa: E731
    paint = mix(paint, FRAME, 0.55 * np.clip(flat["frame"] - flat["seal"] - flat["glass"], 0, 1))
    paint = mix(paint, SEAL, np.clip(flat["seal"] - flat["glass"], 0, 1))
    paint = mix(paint, (138, 141, 146), strips)
    pane = flat["glass"]
    paint = mix(paint, GLASS, pane)
    lines = np.clip(flat["cut"] * (1 - np.clip(glass + pane + flat["seal"], 0, 1)), 0, 1)
    paint *= (1 - 0.30 * lines - 0.35 * cut * (1 - glass))[..., None]
    # light wear: faint patches everywhere, streaks running aft on the belly
    x = np.linspace(ac.NOSE, ac.TAIL, W)
    # the radome is a part of its own with its own paint, and rain and insects wear its tip
    dome = np.clip((RADOME - x) / 0.004 + 0.5, 0, 1)[None]
    worn = np.clip((ac.NOSE + 0.75 - x) / 0.75, 0, 1)[None] ** 2 * np.clip(noise((H, W), (5, 5), 8) * 0.8 + 0.1, 0, 1)
    paint *= 1 - dome[..., None] * np.array([0.018, 0.022, 0.040], np.float32) - (0.14 * worn)[..., None] * np.array([0.8, 0.9, 1.0], np.float32)
    t = np.linspace(-np.pi, np.pi, H)
    low = np.clip((np.abs(t) - 1.75) / 0.9, 0, 1)[:, None]
    streak = noise((H, W), (7, 900), 3) * 0.5 + 0.5
    patch = noise((H, W), (90, 160), 4)
    behind = np.clip((x + 1.0) / 3, 0, 1)[None] * 0.6 + 0.4
    # where the tail gets thin the streaks run together and would look like folds
    calm = np.clip(ac.body_radius(x, np.full(W, 1.4)) / 1.75, 0.05, 1)[None] ** 2
    dirt = np.clip(low * (0.5 + (streak - 0.5) * calm) * behind * 0.26 + 0.018 * patch + 0.012, 0, 1)
    soot = np.clip((x - 16.9) / 1.4, 0, 1)[None] ** 2 * 0.25
    paint = paint * (1 - (dirt * (1 - pane))[..., None] * np.array([0.80, 0.86, 0.95], np.float32)) * (1 - soot[..., None])
    save("body_color", paint)
    clear = np.clip(glass + pane, 0, 1)
    rough = 0.23 + 0.05 * patch + 0.45 * dirt + 0.25 * np.clip(cut + lines, 0, 1)
    rough = rough * (1 - clear) + 0.035 * clear
    save("body_surface", np.stack([255 * (1 - 0.5 * cut), 255 * rough, 255 * metal * (1 - clear)], -1))
    height = -0.0012 * cut - 0.0007 * lines + 0.0016 * raised - 0.0014 * glass + 0.0022 * strips + 0.0010 * np.clip(flat["frame"] - flat["glass"], 0, 1)
    radius = np.maximum(ac.body_radius(x[None], np.array([[1.4]]))[0], 0.15)
    normal = relief(height.astype(np.float32), LONG / W, (2 * np.pi * radius / H)[None])
    # flat cockpit panes on the curved nose
    u1 = int((-16.4 - ac.NOSE) / LONG * W)
    uu, vv = np.meshgrid(np.arange(u1 + 2) + 0.5, np.arange(H) + 0.5)
    xx, tt = ac.NOSE + uu / W * LONG, vv / H * 2 * np.pi - np.pi
    p = ac.around(xx, tt, ac.body_radius(xx, tt))
    tu, tv = np.gradient(p, axis=1), np.gradient(p, axis=0)
    tu /= np.maximum(np.linalg.norm(tu, axis=-1, keepdims=True), 1e-9)
    n = np.cross(tv, tu)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    out = p - np.stack([xx, ac.axis(xx), 0 * xx], -1)
    n *= np.sign((n * out).sum(-1, keepdims=True))
    tu -= n * (tu * n).sum(-1, keepdims=True)
    tu /= np.maximum(np.linalg.norm(tu, axis=-1, keepdims=True), 1e-9)
    rise = np.cross(n, tu)
    rise *= -np.sign((rise * tv).sum(-1, keepdims=True))
    for shape, plane in windows:
        one = Image.new("L", ((u1 + 2) * k, H * k), 0)
        ImageDraw.Draw(one).polygon(shape, fill=255)
        a = np.asarray(one.resize((u1 + 2, H), Image.BOX)).astype(np.float32)[..., None] / 255
        local = np.stack([(tu * plane).sum(-1), (rise * plane).sum(-1), (n * plane).sum(-1)], -1)
        normal[:, : u1 + 2] = normal[:, : u1 + 2] * (1 - a) + local * a
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    save("body_relief", pack(normal))


# ---------------------------------------------------------------- fin, rudder and wingtips
WINGLET_PX = 380.0


def tail_pictures():
    color = np.zeros((4096, 4096, 3), np.float32) + np.array(LIVERY.fin, np.float32)
    cut = np.zeros((4096, 4096), np.float32)
    k = 3
    for side, row in ((1, 4), (-1, 2054)):
        s = Sheet(7.2, 19.72, 1.93, 9.98, ac.TAIL_PX * k, side < 0)
        s.area("paint", [(7, 1.9), (20, 1.9), (20, 10), (7, 10)], LIVERY.fin)
        LIVERY.draw_fin(s, side > 0)
        y = np.linspace(1.95, 9.9, 30)
        s.line("cut", list(zip(ac.fin_lead(y) + 0.32, y)), 0.010, 150)
        s.line("cut", list(zip(ac.fin_hinge(y) - 0.95, y)), 0.008, 110)
        for q in (3.1, 4.4, 5.7, 7.0, 8.3):
            s.line("cut", [(ac.fin_lead(q) + 0.32, q), (ac.fin_hinge(q) - 0.02, q + 0.35)], 0.008, 110)
            s.line("cut", [(ac.fin_hinge(q) + 0.04, q + 0.3), (ac.fin_trail(q), q + 0.55)], 0.008, 90)
        for q in (2.95, 4.9, 6.9, 8.8):
            s.box("cut", ac.fin_hinge(q) - 0.40, q, ac.fin_hinge(q) - 0.12, q + 0.16, 0.05, 130, 0.008)
        w, h = s.size[0] // k, s.size[1] // k
        color[row:row + h, 4:4 + w] = np.asarray(s.layers["paint"].resize((w, h), Image.BOX))
        cut[row:row + h, 4:4 + w] = np.asarray(s.layers["cut"].resize((w, h), Image.BOX)) / 255.0
    # the winglet lies there twice, the face towards the cabin above the other one, and both wear the same
    color[:, 3120:] = LIVERY.winglet
    high, wide = 1060, 4096 - 3120
    s = Sheet(3.4 - 30 / WINGLET_PX, 3.4 + (wide - 30) / WINGLET_PX, (1040 - high) / WINGLET_PX, 1040 / WINGLET_PX, WINGLET_PX * k)
    s.area("paint", [(3, -1), (7, -1), (7, 3), (3, 3)], LIVERY.winglet)
    LIVERY.draw_winglet(s)
    for row in (0, high):
        color[row:row + high, 3120:] = np.asarray(s.layers["paint"].resize((wide, high), Image.BOX))
    patch = noise((4096, 4096), (150, 150), 8)
    color = color * (1 - 0.30 * cut - 0.02 * patch - 0.01)[..., None]
    save("tail_color", color)
    save("tail_surface", np.stack([255 * (1 - 0.4 * cut), 255 * (0.23 + 0.05 * patch + 0.25 * cut), 0 * cut], -1))
    normal = relief(-0.0008 * cut, 1 / ac.TAIL_PX, 1 / ac.TAIL_PX)
    save("tail_relief", pack(normal))


# ---------------------------------------------------------------- engine cowl
def cowl_paint(n, long, around):
    """The livery on the cowl of the left engine, first the half towards the cabin. The right engine shows it the other way round."""
    halves = []
    for left in (False, True):
        s = Sheet(ac.LIP, ac.LIP + long, -around / 2, 0, n * 2 / long, not left)
        s.area("paint", [(-9, -9), (9, -9), (9, 9), (-9, 9)], LIVERY.cowl)
        LIVERY.draw_cowl(s, left)
        halves.append(np.asarray(s.layers["paint"].resize((n, n // 2), Image.BOX)).astype(np.float32))
    return np.concatenate([halves[0][::-1], halves[1]])


def pod_pictures():
    n, k = 2048, 3
    long, around = 3.75, 6.5
    im = {m: Image.new("L", (n * k, n * k), 0) for m in ("cut", "mark")}
    pen = {m: ImageDraw.Draw(v) for m, v in im.items()}

    def spot(x, t):
        return ((x - ac.LIP) / long * n * k, (t + np.pi) / (2 * np.pi) * n * k)

    def loop(x0, x1, t0, t1, level, width=4):
        pen["cut"].line([spot(x0, t0), spot(x1, t0), spot(x1, t1), spot(x0, t1), spot(x0, t0)], fill=level, width=width, joint="curve")
    for x, level, width in ((-5.055, 255, 9), (-3.28, 255, 14), (-1.80, 120, 5)):
        pen["cut"].line([spot(x, -np.pi), spot(x, np.pi)], fill=level, width=width)
    for t in (-np.pi + 0.004, np.pi - 0.004, 0.16, -0.16):
        pen["cut"].line([spot(-5.05, t), spot(-1.61, t)], fill=230, width=9)
    for side in (-1, 1):
        loop(-4.55, -4.20, side * 1.35, side * 1.55, 150)
        loop(-4.05, -3.55, side * 2.35, side * 2.60, 150)
        loop(-2.95, -2.45, side * 1.00, side * 1.22, 130)
        for x in np.linspace(-4.85, -3.45, 6):
            loop(x, x + 0.10, side * (np.pi - 0.10), side * (np.pi - 0.05), 200)
    im = {m: np.asarray(v.resize((n, n), Image.BOX)).astype(np.float32) / 255 for m, v in im.items()}
    cut = im["cut"]
    x, t = np.linspace(ac.LIP, ac.LIP + long, n), np.linspace(-np.pi, np.pi, n)
    patch = noise((n, n), (110, 180), 11)
    heat = np.clip((x + 2.1) / 0.6, 0, 1)[None] * 0.10
    low = np.clip((np.abs(t) - 2.4) / 0.7, 0, 1)[:, None] * (noise((n, n), (9, 500), 12) * 0.5 + 0.5) * 0.25
    color = cowl_paint(n, long, around) * (1 - 0.45 * cut - 0.02 * patch - heat)[..., None] + low[..., None] * np.array([22, 20, 17], np.float32)
    save("pod_color", color)
    save("pod_surface", np.stack([255 * (1 - 0.5 * cut), 255 * (0.20 + 0.05 * patch + 0.3 * cut + 0.35 * low), 0 * cut], -1))
    normal = relief(-0.0014 * cut, long / n, around / n)
    save("pod_relief", pack(normal))


# ---------------------------------------------------------------- wings
def wing_pictures():
    n, k = 4096, 2
    light, matte, inner = (174, 177, 179), (139, 142, 144), (156, 159, 161)
    color = Image.new("RGB", (n * k, n * k), light)
    cut, metal, rough = (Image.new("L", (n * k, n * k), level) for level in (0, 0, 80))
    pc, pt, pm, pr = ImageDraw.Draw(color), ImageDraw.Draw(cut), ImageDraw.Draw(metal), ImageDraw.Draw(rough)

    def spot(z, c, side):
        p = wing.wing_uv(wing.wing_point(np.array(float(z)), np.array(float(c)), side), side) * wing.ATLAS * k
        return float(p[0]), float(p[1])

    def at(c, z):
        """A line across the chord may be a number or the name of an edge of the flaps."""
        return float(wing.edge(z, c)) if isinstance(c, str) else c

    def along(c, z0, z1, side, level, width=3, steps=30):
        pt.line([spot(z, at(c, z), side) for z in np.linspace(z0, z1, steps)], fill=level, width=width, joint="curve")

    def across(z, c0, c1, side, level, width=3):
        pt.line([spot(z, c, side) for c in np.linspace(at(c0, z), at(c1, z), 12)], fill=level, width=width, joint="curve")

    def band(z0, z1, c0, c1, side, fill, pen=pc):
        pen.polygon([spot(z, at(c0, z), side) for z in np.linspace(z0, z1, 40)] + [spot(z, at(c1, z), side) for z in np.linspace(z1, z0, 40)], fill=fill)
    # the top of the tanks wears a dull grey coat against abrasion; the edges around it are glossy
    for z0, z1, c1 in ((1.45, 5.59, 0.66), (5.60, 10.56, 0.728), (10.56, 16.4, 0.70)):
        band(z0, z1, 0.150, c1, 1, matte)
        band(z0, z1, 0.150, c1, 1, 150, pr)
    for side in (1, -1):
        band(1.45, 5.58, 0, 0.055, side, (176, 178, 181))
        band(1.45, 5.58, 0, 0.055, side, 235, pm)
        band(1.45, 5.58, 0, 0.055, side, 60, pr)
        for c, level in ((0.146, 150), (0.30, 26), (0.44, 26), (0.57, 26)):
            along(c, 1.45, 16.9, side, level, 2)
        along(0.66, 1.45, 5.59, side, 130)
        along(0.728, 5.60, 16.9, side, 130)
        for z in np.arange(2.2, 16.6, 0.72):
            across(z, 0.146, 0.66 if z < 5.6 else 0.728, side, 20, 2)
        for z in (5.60, 10.57, 14.10):
            across(z, 0.70, 1.0, side, 200, 4)
    for z0, z1 in wing.SPOILERS:
        band(z0, z1, "spoiler", "shroud", 1, light)
        edge = [spot(z0, at("spoiler", z0), 1), spot(z1, at("spoiler", z1), 1), spot(z1, at("shroud", z1), 1), spot(z0, at("shroud", z0), 1)]
        pt.line(edge + edge[:2], fill=235, width=5, joint="curve")
        for z in np.linspace(z0, z1, 5)[1:-1]:  # hinges
            across(z, at("spoiler", z), at("spoiler", z) + 0.016, 1, 150, 7)
    for side in (1, -1):
        along(wing.HINGE + 0.01, 10.6, 14.06, side, 255, 7)
    along("low", 1.82, 10.54, -1, 235, 5)
    along("end_low", 1.9, 10.5, -1, 160, 4)
    # oval covers of the fuel tanks along the lower skin
    for z in np.arange(2.5, 15.6, 0.66):
        c = 0.38
        size = float(wing.chord(np.array(z)))
        w, h = min(0.23, 0.05 * size + 0.08), min(0.15, 0.036 * size + 0.03)
        ring = [spot(z + w * np.cos(a), c + h * np.sin(a) / size, -1) for a in np.linspace(0, 2 * np.pi, 40)]
        pt.line(ring, fill=95, width=3, joint="curve")
    # black lines around the walkway over the exits
    for c in (0.17, 0.645):
        pc.line([spot(z, c, 1) for z in np.linspace(2.0, 5.3, 20)], fill=(64, 66, 69), width=6)
    # tailplane: lighter skin with a bare front edge
    for row in (10, 730):
        pc.rectangle([3200 * k, (row - 10) * k, 4096 * k, (row + 712) * k], fill=(196, 199, 202))

        def tail_spot(z, c, r=row):
            p = ac.stab_point(np.array(float(z)), np.array(float(c)), 1)
            return (3216 + float(p[2]) * 118) * k, ((float(p[0]) - 13.9) * 118 + r) * k
        front = [tail_spot(z, 0.0) for z in np.linspace(0.2, 7.2, 20)] + [tail_spot(z, 0.07) for z in np.linspace(7.2, 0.2, 20)]
        pc.polygon(front, fill=(182, 184, 187))
        pm.polygon(front, fill=235)
        for c, level in ((0.07, 190), (0.42, 45), (0.735, 255)):
            pt.line([tail_spot(z, c) for z in np.linspace(0.2, 7.1, 12)], fill=level, width=5 if level > 200 else 3)
        for z in np.arange(0.9, 7.0, 0.9):
            pt.line([tail_spot(z, 0.07), tail_spot(z, 0.73)], fill=30, width=2)
    # the flaps' own patch: the part that the wing covers stays cleaner, ribs show faintly
    pc.rectangle([3200 * k, 1490 * k, 4096 * k, 2090 * k], fill=light)
    for z in np.arange(3216, 4096, 74):
        pt.line([(z * k, 1495 * k), (z * k, 2085 * k)], fill=22, width=2)
    pc.rectangle([3200 * k, 2095 * k, 4096 * k, 2680 * k], fill=inner)
    color = np.asarray(color.resize((n, n), Image.BOX)).astype(np.float32)
    cut, metal, rough = (np.asarray(q.resize((n, n), Image.BOX)).astype(np.float32) / 255 for q in (cut, metal, rough))
    patch, soft = noise((n, n), (150, 110), 21), noise((n, n), (520, 34), 22)
    # a few stains that the airflow drew out behind joints and hinges
    thin = np.clip(noise((n, n), (300, 7), 23) - 0.62, 0, 1) * np.clip(noise((n, n), (260, 160), 24) + 0.2, 0, 1)
    dirt = 0.022 * patch + 0.016 * soft + 0.30 * thin
    # exhaust stain on the lower skin behind the engine
    z = (np.arange(n) - 6) / wing.WING_PX + 1.45
    x = (np.arange(n) - 2054) / wing.WING_PX - 4.95
    stain = np.exp(-((z - 5.0) / 0.42) ** 2)[None] * np.clip((x + 0.9) / 2.4, 0, 1)[:, None] * (np.arange(n) > 2050)[:, None] * 0.20
    stain[:, 3200:] = 0
    color = color * (1 - np.clip(dirt + stain, -0.05, 0.5) - 0.42 * cut)[..., None]
    save("wing_color", color)
    dull = rough + 0.05 * patch + 0.03 * soft + 0.2 * stain + 0.2 * cut
    save("wing_surface", np.stack([255 * (1 - 0.5 * cut), 255 * np.clip(dull, 0.15, 0.95), 255 * metal], -1))
    normal = relief(-0.0010 * cut, 1 / wing.WING_PX, 1 / wing.WING_PX)
    save("wing_relief", pack(normal))


def spinner_picture():
    n = 512
    s = Image.new("L", (n * 2, n * 2), 18)
    d = ImageDraw.Draw(s)
    a = np.linspace(0.0, 2 * np.pi * 0.92, 90)
    r = 0.10 + 0.62 * (a / a.max()) ** 0.8
    outer = np.c_[(r + 0.10 * (1 - a / a.max()) + 0.05) * np.cos(a), (r + 0.10 * (1 - a / a.max()) + 0.05) * np.sin(a)]
    inner = np.c_[r * np.cos(a), r * np.sin(a)]
    d.polygon([tuple(p * n * 0.98 + n) for p in np.vstack([outer, inner[::-1]])], fill=235)
    save("spinner_color", np.repeat(np.asarray(s.resize((n, n), Image.BOX))[..., None], 3, 2).astype(np.float32))


if __name__ == "__main__":
    import concurrent.futures as cf
    jobs = [body_pictures, tail_pictures, pod_pictures] + ([wing_pictures, spinner_picture] if NAME == OWN else [])
    wanted = [word for word in sys.argv[2:] if word not in LIVERIES]
    if wanted:
        jobs = [j for j in jobs if j.__name__.split("_")[0] in wanted]
    with cf.ProcessPoolExecutor(3) as pool:
        for job in [pool.submit(j) for j in jobs]:
            job.result()
