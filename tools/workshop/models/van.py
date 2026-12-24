"""A family van with sliding doors of about 2022: 5.15 m long, 2.00 m wide without mirrors, 1.78 m high, axles 3.06 m apart."""
from car_body import *  # noqa: F403
from bench import Model

SPEC = {
    "length": 5.15, "width": 2.00, "wheel": 0.72, "arch_gap": 0.050, "wheelbase": 3.06, "front_overhang": 0.97,
    "top": [(-2.575, 1.08), (-2.35, 1.14), (-1.0, 1.085), (0.0, 1.05), (1.55, 1.05), (2.0, 0.97), (2.35, 0.86), (2.575, 0.76)],
    "sill": [(-2.575, 0.46), (-2.1, 0.33), (-1.6, 0.26), (-1.0, 0.23), (1.2, 0.23), (2.1, 0.23), (2.575, 0.29)],
    "clad": [(-2.575, 0.60), (-2.0, 0.47), (-1.2, 0.34), (1.3, 0.34), (2.1, 0.38), (2.575, 0.41)],
    "nose_lean": [(0.24, 0.09), (0.40, 0.01), (0.55, 0.0), (0.70, 0.04), (0.90, 0.16)],
    "tail_lean": [(0.40, 0.08), (0.62, 0.0), (0.90, 0.0), (1.15, 0.05)],
    "shoulder_drop": 0.08, "floor": 0.40, "clearance": 0.21, "nose_in": 0.17, "tail_in": 0.07,
    "cabin": {
        "rail": [(-2.25, 1.675), (-1.8, 1.72), (-0.6, 1.735), (0.2, 1.72), (0.65, 1.665)],
        "columns": [(1.66, 0.66, "paint"), (1.53, 0.56, "glass"), (0.45, 0.30, "black"), (0.33, 0.20, "glass"), (-0.92, -0.95, "black"),
                    (-1.03, -1.06, "tint"), (-2.27, -2.08, "paint"), (-2.54, -2.26, "paint")],
        "rear_glass": "tint", "rear_low": 2, "roof_in": 0.27,
    },
}


def build():
    m = Model("van", 1024)
    car = Car(SPEC)
    car.skin(m)
    car.cabin(m)
    car.inside(m, (0.55, -0.45, -1.45))
    car.under(m)
    car.wheels(m, 0.245, 5)
    car.arch_lips(m, "paint", PAINT, 0.011)
    for side in (-1, 1):
        car.line(m, side, [(1.12, 0.37), (1.18, 0.70), (1.16, 0.97)])
        car.line(m, side, [(0.38, 0.37), (0.38, 0.97)])
        car.line(m, side, [(-0.98, 0.99), (-0.98, 0.37)])
        car.line(m, side, [(1.12, 0.37), (-0.98, 0.37)], 0.010, "plastic", CLAD)
        # the rail on which the sliding door runs
        car.line(m, side, [(-0.98, 0.955), (-2.20, 0.985)], 0.014, "dark", SOOT, 0.0)
        car.line(m, side, [(1.40, 1.00), (0.0, 1.02), (-1.0, 1.055), (-2.20, 1.09)], 0.008, "chrome", CHROME)
        if side < 0:
            car.line(m, side, [(-2.08, 0.87), (-2.25, 0.87), (-2.25, 0.73), (-2.08, 0.73), (-2.08, 0.87)], 0.004)
        x = car.half(-0.6) - 0.33
        m.pipe("alloy", (0.30, 0.31, 0.32), [(side * (x - 0.03), 0.15, 1.75), (side * x, -0.10, 1.805, 0.1), (side * x, -1.75, 1.795, 0.1),
                                             (side * (x - 0.03), -2.0, 1.72)], 0.018, 8)
    car.door_handle(m, 0.53, 0.91)
    car.door_handle(m, 0.20, 0.91)
    car.mirrors(m, 1.36, 1.16, 0.17, 0.23)
    car.wipers(m)
    front(m, car)
    rear(m, car)
    car.plates(m, 0.45, 0.83)
    car.exhaust(m, 0.58, 0.34)
    return m


def front(m, car):
    low, high = (lambda x: 0.45 + 0.07 * abs(x / 0.50) ** 3), (lambda x: 0.69 - 0.02 * abs(x / 0.50) ** 2)
    car.patch(m, "dark", SOOT, 1, -0.50, 0.50, low, high, 0.009, 14, 4)
    for z in (0.505, 0.565, 0.625):
        car.patch(m, "chrome", CHROME, 1, -0.40, 0.40, z - 0.008, z + 0.008, 0.019, 12, 1)
    car.patch(m, "chrome", CHROME, 1, -0.52, 0.52, lambda x: high(x) - 0.002, lambda x: high(x) + 0.024, 0.020, 16, 1)
    car.patch(m, "chrome", CHROME, 1, -0.05, 0.05, 0.58, 0.64, 0.028, 4, 2)
    for side in (-1, 1):
        a, b = sorted((side * 0.52, side * 0.87))
        lo = lambda x: 0.66 + 0.07 * (abs(x) - 0.52) / 0.35  # noqa: E731
        hi = lambda x: 0.745 + 0.09 * (abs(x) - 0.52) / 0.35  # noqa: E731
        car.patch(m, "plastic", BLACK, 1, a - 0.012, b + 0.012, lambda x: lo(x) - 0.014, lambda x: hi(x) + 0.012, 0.010, 10, 3)
        car.patch(m, "lamp", (0.90, 0.92, 0.94), 1, a, b, lo, hi, 0.021, 10, 3)
        car.patch(m, "chrome", CHROME, 1, a, b, lambda x: hi(x) - 0.018, hi, 0.027, 10, 1)
        a, b = sorted((side * 0.60, side * 0.83))
        car.patch(m, "dark", SOOT, 1, a, b, 0.33, 0.49, 0.009, 7, 2)
        car.patch(m, "lamp", (0.85, 0.86, 0.9), 1, *sorted((side * 0.65, side * 0.77)), 0.39, 0.43, 0.019, 4, 1)
    car.patch(m, "dark", SOOT, 1, -0.46, 0.46, 0.31, 0.40, 0.009, 10, 1)


def rear(m, car):
    for side in (-1, 1):
        a, b = sorted((side * 0.63, side * 0.905))
        car.patch(m, "plastic", BLACK, -1, a - 0.01, b + 0.01, 0.905, 1.075, 0.010, 8, 3)
        car.patch(m, "red", (0.55, 0.01, 0.01), -1, a, b, 0.92, 1.06, 0.022, 8, 3)
        car.patch(m, "lamp", (0.9, 0.9, 0.9), -1, *sorted((side * 0.66, side * 0.80)), 0.94, 0.97, 0.028, 4, 1)
        car.patch(m, "red", (0.6, 0.02, 0.02), -1, *sorted((side * 0.60, side * 0.82)), 0.48, 0.515, 0.018, 4, 1)
        m.pipe("dark", SOOT, [(side * 0.62, car.end_y(side * 0.62, z, -1) - 0.002, z) for z in (0.60, 0.76, 0.92, 1.08)], 0.005, 5, caps=False, density=0.3)
    m.pipe("dark", SOOT, [(x, car.end_y(x, 0.60, -1) - 0.002, 0.60) for x in np.linspace(-0.62, 0.62, 13)], 0.005, 5, caps=False, density=0.3)
    car.patch(m, "chrome", CHROME, -1, -0.36, 0.36, 0.945, 0.975, 0.016, 10, 1)
    car.patch(m, "plastic", CLAD, -1, -0.66, 0.66, 0.40, 0.55, 0.009, 14, 2)
    m.box("red", (0.6, 0.02, 0.02), -0.14, 0.14, -2.30, -2.26, 1.64, 1.665, 0.006, 1)
    m.bar("rubber", BLACK, (-0.05, -2.53, 1.26), (0.38, -2.47, 1.36), 0.015, 0.02, 0.0)
