"""The one picture that all people share: faces and hands, clothes, vest, hair, shoes and eyes.

Cloth that gets its colour in the game is grey here, with the same average for every piece, and alpha 1. The lowest alpha keeps the colour
as it is. For hair, alpha says where there is any.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_closing, distance_transform_edt, gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from wardrobe import VEST_WIDE

WIDE, HIGH = 4096, 2048
CELL, SKIN_HIGH, SMALL = 512, 704, 320
LOWEST = 10  # of 255: the compression would throw away the colour of spots with alpha 0
MIDDLE = 0.216  # average brightness of cloth that takes a colour; the shader divides by it
SKINS = ["young_lightskinned_male_diffuse", "young_lightskinned_male_diffuse3", "young_darkskinned_male_diffuse", "middleage_lightskinned_male_diffuse2",
         "old_lightskinned_male_diffuse", "young_lightskinned_female_diffuse2", "young_darkskinned_female_diffuse", "middleage_lightskinned_female_diffuse"]
CLOTHES = ["male_casualsuit01", "male_casualsuit03", "male_casualsuit05", "male_casualsuit06", "male_elegantsuit01", "female_elegantsuit01",
           "female_sportsuit01", "female_casualsuit01"]
# where the picture of a shoe shows the sock: left, lowest, right, highest place on it
SOCKS = {"shoes01": (0.80, 0.72, 1, 1), "shoes04": (0.80, 0.72, 1, 1), "shoes02": (0.74, 0, 1, 0.17), "shoes05": (0.74, 0, 1, 0.17)}
HAIR = ["short01", "short02", "short04", "long01", "ponytail01", "bob01"]
SHOES = ["shoes02", "shoes04", "shoes01", "shoes05"]
EYES = ["brown", "blue"]
BROWS = ["eyebrow001", "eyebrow002"]
# what each loose piece of a garment is dyed with, in the order of its first corner; one piece can also be split by its place on the picture
DYES = {"male_casualsuit01": None, "male_casualsuit03": ["top", "bottom"], "male_casualsuit05": ["top", "top", "accent", "bottom"],
        "male_casualsuit06": ["top", "bottom"], "male_elegantsuit01": ["bottom", "top"], "female_elegantsuit01": ["bottom", "top"],
        "female_sportsuit01": ["top", "bottom"], "female_casualsuit01": ["top", "bottom"]}
# how strongly the light and dark of the original shows: printed stripes and washed jeans are toned down
CONTRAST = {"male_casualsuit03": {"top": 0.35}, "female_elegantsuit01": {"top": 0.0, "bottom": 1.0}, "male_casualsuit05": {"accent": 0.3},
            "female_sportsuit01": {"top": 0.5, "bottom": 0.15}, "female_casualsuit01": {"top": 0.5}, "male_casualsuit06": {"top": 1.0}}
JEANS = 0.55
# makers' names on shirts, painted over: left, top, right, bottom as shares of the picture
NAMES = {"male_casualsuit06": [(0.19, 0.10, 0.31, 0.17), (0.41, 0.09, 0.66, 0.22), (0.73, 0.14, 0.76, 0.19)], "female_casualsuit01": [(0.69, 0.14, 0.89, 0.34)]}
# where the suit shows shirt and tie
KEEP = {"male_elegantsuit01": [(0.34, 0.0, 0.52, 0.20)]}
# the islands of the body's own picture: share of their size here, and where they go in a cell
SKIN_PIECES = {0: (0.5, 2, 6), 4: (0.31, 380, 6), 7: (0.31, 380, 146), 2: (0.082, 380, 286), 5: (0.16, 380, 440), 8: (0.16, 442, 440),
               1: (0.16, 380, 520), 3: (0.2, 440, 520), 6: (0.2, 476, 520)}


def to_light(c):
    c = np.asarray(c, float) / 255
    return np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def from_light(c):
    c = np.clip(c, 0, 1)
    return np.round(255 * np.where(c < 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)).astype(np.uint8)


def loose(count, faces):
    """Numbers the pieces that hang together, in the order of their first corner."""
    e = np.array([(f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f))])
    label = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (count, count)), directed=False)[1]
    order = {}
    for x in label[np.unique(np.concatenate([np.array(f) for f in faces]))]:
        order.setdefault(int(x), len(order))
    return np.array([order.get(int(x), -1) for x in label])


def dyes(name, part):
    """What every face of a garment is dyed with."""
    if DYES[name] is None:
        # jacket and trousers hang together here, but lie in different places on the picture
        middle = np.array([part.maps[m].mean(0)[0] for m in part.face_maps])
        return ["bottom" if 0.35 < u < 0.705 else "top" for u in middle]
    label = loose(len(part.places), part.faces)
    return [DYES[name][min(label[f[0]], len(DYES[name]) - 1)] for f in part.faces]


class Sheet:
    def __init__(self, data):
        self.data = data
        self.islands = loose(len(data.maps), data.face_maps)
        self.boxes = {}
        for n, name in enumerate(SKINS):
            self.boxes[name] = (n * CELL, 0)
        for n, name in enumerate(CLOTHES):
            self.boxes[name] = (n * CELL, SKIN_HIGH, CELL, CELL)
        self.boxes["vest"] = (0, SKIN_HIGH + CELL, 2 * CELL, CELL)
        for n, name in enumerate(HAIR):
            self.boxes[name] = ((n + 2) * CELL, SKIN_HIGH + CELL, CELL, CELL)
        low = SKIN_HIGH + 2 * CELL
        for n, name in enumerate(SHOES + ["knit"]):
            self.boxes[name] = (n * SMALL, low, SMALL, SMALL)
        for n, name in enumerate(EYES):
            self.boxes[name] = (5 * SMALL, low + n * 160, 160, 160)
        for n, name in enumerate(BROWS):
            self.boxes[name] = (5 * SMALL + 160, low + n * 160, 320, 160)

    def _pieces(self):
        maps = self.data.maps
        for island, (size, x, y) in SKIN_PIECES.items():
            own = maps[self.islands == island]
            u0, v1 = own[:, 0].min() - 0.003, own[:, 1].max() + 0.003
            u1, v0 = own[:, 0].max() + 0.003, own[:, 1].min() - 0.003
            yield island, (u0, 1 - v1, u1, 1 - v0), (x, y, round((u1 - u0) * 2048 * size), round((v1 - v0) * 2048 * size))

    def skin(self, name, maps):
        """Moves the picture places of bare skin to a skin's cell."""
        left, top = self.boxes[name]
        out = np.zeros_like(maps)
        for island, (a, b, c, d), (x, y, w, h) in self._pieces():
            on = self.islands == island
            out[on, 0] = left + x + (maps[on, 0] - a) / (c - a) * w
            out[on, 1] = top + y + (1 - maps[on, 1] - b) / (d - b) * h
        return out / [WIDE, HIGH]

    def cell(self, name, maps):
        """The same for everything that has a cell of its own."""
        x, y, w, h = self.boxes[name]
        rim = 3
        u, v = np.clip(maps[:, 0], 0, 1), np.clip(1 - maps[:, 1], 0, 1)
        if name in BROWS:
            v = np.clip((v - 0.28) / 0.64, 0, 1)
        return np.stack([x + rim + u * (w - 2 * rim), y + rim + v * (h - 2 * rim)], 1) / [WIDE, HIGH]

    # ---- drawing

    def draw(self, parts):
        """`parts` holds one fitted part for every garment, because its faces show which spots belong to what."""
        out = np.zeros((HIGH, WIDE, 4), np.uint8)
        out[..., :3] = 90
        folder = self.data.dress
        for name in SKINS:
            picture = Image.open(folder / "skins/textures" / f"{name}.png").convert("RGB")
            left, top = self.boxes[name]
            for island, box, (x, y, w, h) in self._pieces():
                source = [np.clip(v, 0, 1) * 2048 for v in box]
                out[top + y:top + y + h, left + x:left + x + w, :3] = picture.resize((w, h), Image.LANCZOS, source)
                out[top + y:top + y + h, left + x:left + x + w, 3] = 0
        for name in CLOTHES:
            self._put(out, name, self._cloth(name, parts[name]))
        for name in HAIR:
            self._put(out, name, self._hair(Image.open(folder / "hair" / name / f"{name}_diffuse.png")))
        for name in SHOES:
            picture = np.asarray(Image.open(folder / "clothes" / name / f"{name}_diffuse.png").convert("RGB").resize((SMALL, SMALL), Image.LANCZOS))
            if name == "shoes01":
                picture = (picture * 0.38 + picture.mean(2, keepdims=True) * 0.30).astype(np.uint8)
            self._put(out, name, np.dstack([picture, np.zeros((SMALL, SMALL), np.uint8)]))
        for name in EYES:
            picture = Image.open(folder / "eyes/materials" / f"{name}_eye.png").convert("RGB").resize((160, 160), Image.LANCZOS)
            self._put(out, name, np.dstack([np.asarray(picture), np.zeros((160, 160), np.uint8)]))
        for name in BROWS:
            picture = Image.open(folder / "eyebrows" / name / f"{name}.png").convert("RGBA").resize((320, 160), Image.LANCZOS, (0, 0.28 * 512, 512, 0.92 * 512))
            brow = np.asarray(picture).copy()
            brow[..., :3] = 128
            self._put(out, name, brow)
        self._put(out, "knit", self._knit())
        self._put(out, "vest", self._vest())
        out[..., 3] = np.maximum(out[..., 3], LOWEST)
        return Image.fromarray(out)

    def _put(self, out, name, picture):
        x, y, w, h = self.boxes[name]
        out[y:y + h, x:x + w] = picture

    def _cloth(self, name, part):
        folder = self.data.dress / "clothes" / name
        size = 1024
        light = to_light(np.asarray(Image.open(folder / f"{name}_diffuse.png").convert("RGB").resize((size, size), Image.LANCZOS)))
        shade = folder / f"{name}_ao.png"
        folds = np.asarray(Image.open(shade).convert("L").resize((size, size), Image.LANCZOS)) / 255.0 if shade.exists() else np.ones((size, size))
        grey = light @ [0.2126, 0.7152, 0.0722]
        for a, b, c, d in NAMES.get(name, []):
            y, x = slice(int(b * size), int(d * size)), slice(int(a * size), int(c * size))
            rim = np.concatenate([grey[y.start - 6:y.start, x].ravel(), grey[y.stop:y.stop + 6, x].ravel()])
            grey[y, x] = np.median(rim)
        kinds = np.array(dyes(name, part))
        done, ground = np.zeros((size, size, 4)), np.zeros((size, size), bool)
        for kind in np.unique(kinds):
            mask = Image.new("L", (size, size))
            pen = ImageDraw.Draw(mask)
            for i in np.flatnonzero(kinds == kind):
                m = part.maps[part.face_maps[i]]
                pen.polygon([(u * size, (1 - v) * size) for u, v in m], fill=255)
            on = np.asarray(mask) > 0
            jeans = kind == "bottom" and name not in ("male_elegantsuit01", "female_elegantsuit01", "female_sportsuit01")
            strength = CONTRAST.get(name, {}).get(kind, JEANS if jeans else 1.0)
            value = np.maximum(grey, 0.004) ** strength
            value *= folds ** 0.9
            value = value / value[on].mean() * MIDDLE
            done[on, :3] = value[on, None]
            done[on, 3] = 1
            ground |= on
        if name in KEEP:
            # shirt, cuffs and tie are light; the dark stripes of the tie lie between light ones
            white = binary_closing(grey > 0.20, iterations=9) & ground
            box = np.zeros((size, size), bool)
            for a, b, c, d in KEEP[name]:
                box[int(b * size):int(d * size), int(a * size):int(c * size)] = True
            white = gaussian_filter((white & (box | (grey > 0.25))).astype(float), 1.0)[..., None] * ground[..., None]
            done[..., :3] = done[..., :3] * (1 - white) + light * white
            done[..., 3] *= 1 - white[..., 0]
        # colours run on beyond the edges, so that far-off, smaller versions of the picture mix in nothing foreign
        nearest = distance_transform_edt(~ground, return_distances=False, return_indices=True)
        done = done[nearest[0], nearest[1]]
        small = done.reshape(CELL, 2, CELL, 2, 4).mean((1, 3))
        return np.dstack([from_light(small[..., :3]), np.round(small[..., 3] * 255).astype(np.uint8)])

    def _hair(self, picture):
        rgba = np.asarray(picture.convert("RGBA").resize((1024, 1024), Image.LANCZOS))
        grey, cover = to_light(rgba[..., :3]) @ [0.2126, 0.7152, 0.0722], rgba[..., 3] / 255.0
        solid = cover > 0.6
        value = np.maximum(grey, 0.003) ** 0.8
        value = value / value[solid].mean() * MIDDLE
        nearest = distance_transform_edt(~solid, return_distances=False, return_indices=True)
        value = np.where(solid, value, value[nearest[0], nearest[1]])
        small, cover = value.reshape(CELL, 2, CELL, 2).mean((1, 3)), cover.reshape(CELL, 2, CELL, 2).mean((1, 3))
        return np.dstack([from_light(np.repeat(small[..., None], 3, 2)), np.round(cover * 255).astype(np.uint8)])

    def _knit(self):
        y, x = np.mgrid[0:SMALL, 0:SMALL] / SMALL
        rib = 0.5 + 0.5 * np.cos(x * 2 * np.pi * 44)
        stitch = 0.5 + 0.5 * np.cos(y * 2 * np.pi * 60 + np.pi * (np.floor(x * 88) % 2))
        value = MIDDLE * (0.55 + 0.6 * rib + 0.2 * stitch)
        return np.dstack([from_light(np.repeat(value[..., None], 3, 2)), np.full((SMALL, SMALL), 255, np.uint8)])

    def _vest(self):
        """Front on the left, back on the right. Alpha 1 takes the vest's colour; silver, trim, zip and badge keep theirs."""
        fine = 4
        k = CELL / VEST_WIDE * fine  # dots in a metre
        size = CELL * fine
        noise = np.random.default_rng(5)
        halves = []
        for back in (False, True):
            color = Image.new("RGB", (size, size), (128, 128, 128))
            alpha = Image.new("L", (size, size), 255)
            pens = ImageDraw.Draw(color), ImageDraw.Draw(alpha)

            def box(x0, x1, y0, y1, c, keep=True):
                spot = [size / 2 + x0 * k, size - y1 * k, size / 2 + x1 * k, size - y0 * k]
                pens[0].rectangle(spot, fill=c)
                pens[1].rectangle(spot, fill=0 if keep else 255)

            silver, trim, dark = (199, 201, 203), (232, 92, 28), (30, 32, 36)
            for x in (-0.118, 0.118):
                box(x - 0.040, x + 0.040, 0.13, 0.68, trim)
            box(-0.34, 0.34, 0.095, 0.175, trim)
            for x in (-0.118, 0.118):
                box(x - 0.025, x + 0.025, 0.13, 0.68, silver)
            box(-0.34, 0.34, 0.110, 0.160, silver)
            if back:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(0.052 * k))
                for text, y in (("RAMP", 0.365), ("CREW", 0.300)):
                    spot = (size / 2, size - y * k)
                    pens[0].text(spot, text, font=font, fill=dark, anchor="mm")
                    pens[1].text(spot, text, font=font, fill=0, anchor="mm")
            else:
                box(-0.006, 0.006, 0.0, 0.45, dark)
                for side in (-1, 1):
                    a, b = sorted((side * 0.045, side * 0.165))
                    for y in (0.012, 0.090):
                        box(a, b, y - 0.001, y + 0.001, (92, 92, 92), False)
                    for x in (a, b):
                        box(x - 0.001, x + 0.001, 0.012, 0.090, (92, 92, 92), False)
                # the badge everybody wears airside
                box(-0.100, -0.046, 0.255, 0.335, (236, 238, 240))
                box(-0.100, -0.046, 0.318, 0.335, (28, 70, 140))
                box(-0.092, -0.070, 0.284, 0.312, (150, 118, 98))
                for y in (0.264, 0.274):
                    box(-0.092, -0.054, y, y + 0.003, (70, 74, 80))
            light = to_light(np.asarray(color)).reshape(CELL, fine, CELL, fine, 3).mean((1, 3))
            cover = (np.asarray(alpha) / 255.0).reshape(CELL, fine, CELL, fine).mean((1, 3))
            weave = 1 + 0.05 * gaussian_filter(noise.standard_normal((CELL, CELL)), 0.8) + 0.10 * gaussian_filter(noise.standard_normal((CELL, CELL)), 14) * 14
            halves.append(np.dstack([from_light(light * np.clip(weave, 0.6, 1.3)[..., None]), np.round(cover * 255).astype(np.uint8)]))
        return np.concatenate(halves, 1)
