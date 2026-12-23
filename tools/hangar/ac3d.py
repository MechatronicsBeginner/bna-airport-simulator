"""Reads AC3D files, the format of FlightGear's aircraft."""


def parse(path):
    """The root object: name, place, corner points, faces and children. Faces hold their flags and (point, u, v) corners."""
    lines = open(path, encoding="latin-1").read().split("\n")
    at = 0

    def surface():
        nonlocal at
        out = {"flags": 0, "corners": []}
        while True:
            words = lines[at].split()
            at += 1
            if words[0] == "SURF":
                out["flags"] = int(words[1], 16)
            elif words[0] == "refs":
                for _ in range(int(words[1])):
                    point, u, v = lines[at].split()
                    out["corners"].append((int(point), float(u), float(v)))
                    at += 1
                return out

    def thing():
        nonlocal at
        out = {"name": "", "loc": (0.0, 0.0, 0.0), "points": [], "faces": [], "kids": []}
        at += 1
        while at < len(lines):
            words = lines[at].split()
            if words and words[0] == "name":
                out["name"] = lines[at][5:].strip().strip('"')
            elif words and words[0] == "loc":
                out["loc"] = tuple(map(float, words[1:4]))
            elif words and words[0] == "numvert":
                for _ in range(int(words[1])):
                    at += 1
                    out["points"].append(tuple(map(float, lines[at].split()[:3])))
            elif words and words[0] == "numsurf":
                at += 1
                out["faces"] = [surface() for _ in range(int(words[1]))]
                continue
            elif words and words[0] == "kids":
                at += 1
                for _ in range(int(words[1])):
                    skip_to_object()
                    out["kids"].append(thing())
                return out
            at += 1
        return out

    def skip_to_object():
        nonlocal at
        while not lines[at].startswith("OBJECT"):
            at += 1

    skip_to_object()
    return thing()


def walk(node, offset=(0.0, 0.0, 0.0)):
    """Every object with its place in the whole model."""
    place = tuple(a + b for a, b in zip(offset, node["loc"]))
    yield node, place
    for kid in node["kids"]:
        yield from walk(kid, place)


def triangles(node):
    """Corner numbers of all filled faces, cut into fans."""
    out = []
    for face in node["faces"]:
        if face["flags"] & 15 == 0:
            c = [corner[0] for corner in face["corners"]]
            out += [(c[0], c[i], c[i + 1]) for i in range(1, len(c) - 1)]
    return out
