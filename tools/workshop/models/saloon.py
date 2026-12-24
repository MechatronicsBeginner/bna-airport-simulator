"""A mid-size four-door saloon of about 2022: 4.88 m long, 1.84 m wide without mirrors, 1.45 m high, axles 2.82 m apart."""
from car_body import *  # noqa: F403
from bench import Model

SPEC = {
    "length": 4.88, "width": 1.84, "wheel": 0.69, "arch_gap": 0.050, "wheelbase": 2.82, "front_overhang": 0.97,
    "top": [(-2.44, 0.98), (-2.25, 1.045), (-1.75, 1.03), (-1.0, 0.985), (0.0, 0.945), (1.10, 0.93), (1.7, 0.865), (2.2, 0.77), (2.44, 0.70)],
    "sill": [(-2.44, 0.44), (-2.0, 0.33), (-1.55, 0.24), (-0.9, 0.21), (1.0, 0.21), (1.9, 0.21), (2.44, 0.27)],
    "clad": [(-2.44, 0.56), (-1.9, 0.44), (-1.2, 0.30), (1.3, 0.30), (2.0, 0.34), (2.44, 0.37)],
    "nose_lean": [(0.22, 0.09), (0.36, 0.01), (0.46, 0.0), (0.60, 0.03), (0.80, 0.13)],
    "tail_lean": [(0.40, 0.08), (0.62, 0.0), (0.85, 0.0), (1.05, 0.05)],
    "shoulder_drop": 0.075, "floor": 0.36, "clearance": 0.20, "nose_in": 0.15, "tail_in": 0.12,
    "cabin": {
        "rail": [(-1.10, 1.355), (-0.75, 1.40), (-0.3, 1.41), (0.05, 1.40), (0.28, 1.375)],
        "columns": [(1.20, 0.28, "paint"), (1.08, 0.20, "glass"), (0.02, -0.13, "black"), (-0.09, -0.23, "glass"), (-0.97, -0.84, "black"),
                    (-1.06, -0.90, "tint"), (-1.38, -0.99, "paint"), (-1.80, -1.12, "paint")],
        "crown": 0.04, "rear_glass": "glass", "rear_low": 2, "roof_in": 0.29,
    },
}


def build():
    m = Model("saloon", 1024)
    car = Car(SPEC)
    car.skin(m)
    car.cabin(m)
    car.inside(m, (0.22, -0.55))
    car.under(m)
    car.wheels(m, 0.235, 7)
    car.arch_lips(m, "paint", PAINT, 0.010)
    for side in (-1, 1):
        car.line(m, side, [(1.02, 0.33), (1.08, 0.62), (1.07, 0.86)])
        car.line(m, side, [(-0.04, 0.33), (-0.04, 0.86)])
        car.line(m, side, [(-1.17, 0.87), (-1.12, 0.66), (-0.99, 0.54), (-0.94, 0.33)])
        car.line(m, side, [(1.02, 0.33), (-0.94, 0.33)], 0.009, "plastic", CLAD)
        car.line(m, side, [(1.05, 0.90), (0.0, 0.915), (-1.0, 0.955), (-1.70, 0.995)], 0.008, "chrome", CHROME)
        if side < 0:
            car.line(m, side, [(-1.65, 0.90), (-1.82, 0.90), (-1.82, 0.77), (-1.65, 0.77), (-1.65, 0.90)], 0.004)
    car.door_handle(m, 0.14, 0.81)
    car.door_handle(m, -0.90, 0.83)
    car.mirrors(m, 0.95, 1.02, 0.14, 0.21)
    car.wipers(m)
    front(m, car)
    rear(m, car)
    car.plates(m, 0.42, 0.78)
    car.exhaust(m, 0.52, 0.31)
    m.add(hull([(0, -0.90, 1.41), (0, -1.12, 1.37), (-0.02, -1.07, 1.37), (0.02, -1.07, 1.37), (0, -1.09, 1.48)], 0.006, 1), "coat", BLACK)
    return m


def front(m, car):
    low, high = (lambda x: 0.42 + 0.10 * abs(x / 0.48) ** 3), (lambda x: 0.645 - 0.02 * abs(x / 0.48) ** 2)
    car.patch(m, "dark", SOOT, 1, -0.48, 0.48, low, high, 0.009, 14, 4)
    for z in (0.47, 0.525, 0.58):
        car.patch(m, "plastic", (0.10, 0.10, 0.11), 1, -0.38, 0.38, z - 0.009, z + 0.009, 0.019, 12, 1)
    car.patch(m, "chrome", CHROME, 1, -0.50, 0.50, lambda x: high(x) - 0.002, lambda x: high(x) + 0.022, 0.020, 16, 1)
    car.patch(m, "chrome", CHROME, 1, -0.045, 0.045, 0.54, 0.60, 0.027, 4, 2)
    for side in (-1, 1):
        a, b = sorted((side * 0.46, side * 0.82))
        lo = lambda x: 0.64 + 0.055 * (abs(x) - 0.46) / 0.36  # noqa: E731
        hi = lambda x: 0.705 + 0.065 * (abs(x) - 0.46) / 0.36  # noqa: E731
        car.patch(m, "plastic", BLACK, 1, a - 0.012, b + 0.012, lambda x: lo(x) - 0.014, lambda x: hi(x) + 0.012, 0.010, 10, 2)
        car.patch(m, "lamp", (0.90, 0.92, 0.94), 1, a, b, lo, hi, 0.021, 10, 2)
        car.patch(m, "chrome", CHROME, 1, a, b, lambda x: hi(x) - 0.016, hi, 0.027, 10, 1)
        a, b = sorted((side * 0.56, side * 0.78))
        car.patch(m, "dark", SOOT, 1, a, b, 0.31, lambda x: 0.47 + 0.10 * (abs(x) - 0.56), 0.009, 7, 2)
    car.patch(m, "dark", SOOT, 1, -0.44, 0.44, 0.29, 0.37, 0.009, 10, 1)


def rear(m, car):
    for side in (-1, 1):
        a, b = sorted((side * 0.42, side * 0.805))
        car.patch(m, "plastic", BLACK, -1, a - 0.01, b + 0.01, 0.855, 0.975, 0.010, 10, 2)
        car.patch(m, "red", (0.55, 0.01, 0.01), -1, a, b, 0.87, 0.96, 0.021, 10, 2)
        car.patch(m, "lamp", (0.9, 0.9, 0.9), -1, *sorted((side * 0.44, side * 0.56)), 0.88, 0.905, 0.027, 4, 1)
        car.patch(m, "red", (0.6, 0.02, 0.02), -1, *sorted((side * 0.55, side * 0.74)), 0.44, 0.47, 0.017, 4, 1)
    car.patch(m, "red", (0.45, 0.01, 0.01), -1, -0.43, 0.43, 0.925, 0.95, 0.015, 12, 1)
    car.patch(m, "chrome", CHROME, -1, -0.045, 0.045, 0.96, 0.995, 0.015, 3, 1)
    car.patch(m, "plastic", CLAD, -1, -0.62, 0.62, 0.36, 0.52, 0.009, 14, 2)
    car.patch(m, "chrome", CHROME, -1, -0.36, 0.36, 0.515, 0.535, 0.016, 10, 1)
    # the boot lid's gap
    for side in (-1, 1):
        m.pipe("dark", SOOT, [(side * 0.66, car.end_y(side * 0.66, z, -1) - 0.002, z) for z in (0.62, 0.74, 0.86)], 0.0045, 5, caps=False, density=0.3)
    m.pipe("dark", SOOT, [(x, car.end_y(x, 0.62, -1) - 0.002, 0.62) for x in np.linspace(-0.66, 0.66, 13)], 0.0045, 5, caps=False, density=0.3)
    m.box("red", (0.6, 0.02, 0.02), -0.12, 0.12, -1.20, -1.16, 1.32, 1.34, 0.005, 1)
