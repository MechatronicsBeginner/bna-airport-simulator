"""A crew cab pickup of about 2022: 5.85 m long, 2.03 m wide without mirrors, 1.95 m high, axles 3.68 m apart, an open bed."""
from car_body import *  # noqa: F403
from bench import Model

BED = (-2.83, -0.84)
FLOOR = 0.92

SPEC = {
    "length": 5.85, "width": 2.03, "wheel": 0.83, "arch_gap": 0.060, "wheelbase": 3.68, "front_overhang": 0.98,
    "top": [(-2.93, 1.40), (-2.0, 1.40), (-0.9, 1.40), (0.0, 1.39), (1.50, 1.39), (2.0, 1.36), (2.6, 1.30), (2.93, 1.22)],
    "sill": [(-2.93, 0.62), (-2.5, 0.52), (-2.0, 0.44), (-1.0, 0.42), (1.2, 0.42), (2.3, 0.44), (2.93, 0.52)],
    "clad": [(-2.93, 0.78), (-2.5, 0.70), (-2.0, 0.55), (-1.0, 0.52), (1.2, 0.52), (2.3, 0.70), (2.93, 0.76)],
    "nose_lean": [(0.50, 0.08), (0.65, 0.0), (1.0, 0.0), (1.30, 0.07)],
    "tail_lean": [(0.60, 0.02), (1.40, 0.02)], "nose_curve": 0.13, "tail_curve": 0.03,
    "shoulder_drop": 0.09, "floor": 0.66, "clearance": 0.34, "nose_in": 0.11, "tail_in": 0.03, "end_round": 0.14, "flare": 0.03,
    "open": [BED], "crown": 0.055,
    "cabin": {
        "rail": [(-0.70, 1.855), (-0.3, 1.89), (0.4, 1.90), (0.75, 1.89), (0.98, 1.85)],
        "columns": [(1.55, 0.98, "paint"), (1.43, 0.89, "glass"), (0.43, 0.38, "black"), (0.30, 0.26, "glass"), (-0.60, -0.57, "paint"),
                    (-0.78, -0.69, "paint")],
        "crown": 0.05, "rear_glass": "tint", "rear_low": 3, "roof_in": 0.27, "bow": (0.10, 0.06, -0.02, -0.03),
    },
}


def build():
    m = Model("pickup", 1024)
    car = Car(SPEC)
    car.skin(m)
    car.cabin(m)
    car.inside(m, (0.55, -0.10))
    car.under(m)
    car.wheels(m, 0.28, 6)
    car.arch_lips(m, "plastic", CLAD, 0.035)
    for side in (-1, 1):
        car.line(m, side, [(1.50, 0.60), (1.52, 1.00), (1.50, 1.30)])
        car.line(m, side, [(0.36, 0.60), (0.36, 1.30)])
        car.line(m, side, [(-0.76, 0.60), (-0.76, 1.30)])
        car.line(m, side, [(1.50, 0.60), (-0.76, 0.60)])
        # the gap between cab and bed
        car.line(m, side, [(-0.85, 0.54), (-0.85, 1.31)], 0.009)
        if side < 0:
            car.line(m, side, [(-1.05, 1.22), (-1.22, 1.22), (-1.22, 1.07), (-1.05, 1.07), (-1.05, 1.22)], 0.004)
        # step boards on their arms
        x = side * (car.W + 0.02)
        m.box("alloy", (0.42, 0.43, 0.45), x - 0.09, x + 0.09, -0.95, 1.25, 0.37, 0.43, 0.025, 2)
        m.box("tread", (0.06, 0.06, 0.065), x - 0.065, x + 0.065, -0.88, 1.18, 0.428, 0.442, 0.004, 1)
        for y in (-0.7, 0.2, 1.0):
            m.bar("coat", BLACK, (side * 0.6, y, 0.45), (x, y, 0.39), 0.06, 0.04, 0.008)
    car.door_handle(m, 0.55, 1.22)
    car.door_handle(m, -0.55, 1.22)
    car.mirrors(m, 1.30, 1.50, 0.26, 0.24)
    car.wipers(m)
    bed(m, car)
    front(m, car)
    rear(m, car)
    car.plates(m, 0.66, 0.74)
    car.exhaust(m, 0.62, 0.48)
    return m


def bed(m, car):
    y0, y1 = BED
    top = car.top(-1.8)
    x = car.inner(-1.8)
    m.box("coat", (0.05, 0.052, 0.056), -x, x, y0, y1, FLOOR - 0.04, FLOOR, 0.0, density=0.5)
    for k in range(-6, 7):
        m.box("coat", (0.05, 0.052, 0.056), k * 0.115 - 0.03, k * 0.115 + 0.03, y0 + 0.04, y1 - 0.04, FLOOR - 0.002, FLOOR + 0.018, 0.008, 1)
    for side in (-1, 1):
        ys = np.linspace(y0, y1, 9)
        wall = [[(side * car.inner(y), y, FLOOR - 0.02), (side * car.inner(y), y, car.top(y))] for y in ys]
        for raw in grid(wall, lambda p, side=side: np.array([side * 2.0, p[1], p[2]])).values():
            m.add(raw, "coat", (0.05, 0.052, 0.056))
        m.box("coat", (0.05, 0.052, 0.056), side * (x - 0.20), side * x, -2.15, -1.32, FLOOR, FLOOR + 0.17, 0.06, 2)
        m.pipe("plastic", CLAD, [(side * (car.inner(y) + 0.02), y, car.top(y) - 0.004) for y in ys], 0.03, 8, density=0.3)
    for y, long in ((y0, -0.03), (y1, 0.03)):
        w = car.inner(y)
        m.box("coat", (0.05, 0.052, 0.056), -w, w, y - 0.012, y + 0.012, FLOOR - 0.02, top + 0.01, 0.006, 1)
        m.box("plastic", CLAD, -w - 0.03, w + 0.03, y + min(long, 0), y + max(long, 0), top - 0.02, top + 0.035, 0.012, 2)


def front(m, car):
    low, high = (lambda x: 0.84 + 0.04 * abs(x / 0.56) ** 6), (lambda x: 1.17 - 0.03 * abs(x / 0.56) ** 6)
    car.patch(m, "chrome", CHROME, 1, -0.58, 0.58, lambda x: low(x) - 0.035, lambda x: high(x) + 0.035, 0.010, 14, 5)
    car.patch(m, "dark", SOOT, 1, -0.54, 0.54, low, high, 0.021, 14, 5)
    for z in (0.92, 1.005, 1.09):
        car.patch(m, "chrome", CHROME, 1, -0.53, 0.53, z - 0.014, z + 0.014, 0.032, 14, 1)
    car.patch(m, "plastic", BLACK, 1, -0.09, 0.09, 0.975, 1.035, 0.042, 5, 2)
    for side in (-1, 1):
        a, b = sorted((side * 0.62, side * 0.885))
        car.patch(m, "plastic", BLACK, 1, a - 0.012, b + 0.012, 0.935, 1.20, 0.010, 8, 4)
        car.patch(m, "lamp", (0.90, 0.92, 0.94), 1, a, b, 1.03, 1.185, 0.022, 8, 3)
        car.patch(m, "amber", (1.0, 0.45, 0.02), 1, a, b, 0.955, 1.01, 0.022, 8, 1)
        a, b = sorted((side * 0.60, side * 0.82))
        car.patch(m, "dark", SOOT, 1, a, b, 0.60, 0.71, 0.009, 6, 2)
        car.patch(m, "lamp", (0.85, 0.86, 0.9), 1, *sorted((side * 0.65, side * 0.77)), 0.635, 0.675, 0.019, 4, 1)
    car.patch(m, "alloy", (0.45, 0.46, 0.48), 1, -0.48, 0.48, 0.54, 0.60, 0.016, 12, 1)


def rear(m, car):
    for side in (-1, 1):
        a, b = sorted((side * 0.80, side * 0.925))
        car.patch(m, "plastic", BLACK, -1, a - 0.01, b + 0.01, 0.93, 1.34, 0.010, 4, 5)
        car.patch(m, "red", (0.55, 0.01, 0.01), -1, a, b, 0.945, 1.32, 0.022, 4, 5)
        car.patch(m, "lamp", (0.9, 0.9, 0.9), -1, a, b, 1.05, 1.11, 0.028, 4, 1)
        m.pipe("dark", SOOT, [(side * 0.80, car.end_y(side * 0.80, z, -1) - 0.002, z) for z in (0.86, 1.1, 1.35)], 0.006, 5, caps=False, density=0.3)
    m.pipe("dark", SOOT, [(x, car.end_y(x, 0.86, -1) - 0.002, 0.86) for x in np.linspace(-0.80, 0.80, 13)], 0.006, 5, caps=False, density=0.3)
    car.patch(m, "plastic", BLACK, -1, -0.14, 0.14, 1.20, 1.27, 0.018, 4, 1)
    # the step bumper
    y = car.rear
    m.box("alloy", (0.45, 0.46, 0.48), -0.96, 0.96, y - 0.07, y + 0.10, 0.54, 0.68, 0.035, 2)
    m.box("tread", (0.06, 0.06, 0.065), -0.55, 0.55, y - 0.065, y + 0.02, 0.675, 0.69, 0.004, 1)
