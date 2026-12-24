"""A mid-size family SUV of about 2022: 4.80 m long, 1.90 m wide without mirrors, 1.74 m high, axles 2.76 m apart."""
from car_body import *  # noqa: F403
from bench import Model

SPEC = {
    "length": 4.80, "width": 1.90, "wheel": 0.75, "arch_gap": 0.052, "wheelbase": 2.76, "front_overhang": 0.95,
    "top": [(-2.40, 1.10), (-2.15, 1.16), (-1.0, 1.12), (0.0, 1.085), (1.05, 1.07), (1.6, 1.025), (2.1, 0.95), (2.40, 0.88)],
    "sill": [(-2.40, 0.50), (-2.0, 0.40), (-1.55, 0.31), (-0.9, 0.28), (1.0, 0.28), (1.9, 0.29), (2.40, 0.34)],
    "clad": [(-2.40, 0.68), (-1.9, 0.56), (-1.0, 0.44), (1.2, 0.44), (2.0, 0.50), (2.40, 0.52)],
    "nose_lean": [(0.30, 0.10), (0.45, 0.02), (0.60, 0.0), (0.75, 0.02), (0.95, 0.10)],
    "tail_lean": [(0.45, 0.07), (0.65, 0.0), (0.90, 0.01), (1.15, 0.09)],
    "cabin": {
        "rail": [(-1.95, 1.60), (-1.45, 1.665), (-0.6, 1.69), (0.0, 1.675), (0.30, 1.63)],
        "columns": [(1.12, 0.30, "paint"), (1.00, 0.21, "glass"), (0.02, -0.06, "black"), (-0.10, -0.17, "glass"), (-1.04, -1.06, "black"),
                    (-1.15, -1.17, "tint"), (-1.82, -1.62, "paint"), (-2.27, -1.95, "paint")],
        "rear_glass": "tint", "rear_low": 2,
    },
}


def build():
    m = Model("suv", 1024)
    car = Car(SPEC)
    car.skin(m)
    car.cabin(m)
    car.inside(m, (0.30, -0.65))
    car.under(m)
    car.wheels(m, 0.26, 5)
    car.arch_lips(m, "plastic", CLAD, 0.018)
    details(m, car)
    return m


def details(m, car):
    for side in (-1, 1):
        # doors, fuel flap and the step of the sill
        car.line(m, side, [(0.97, 0.46), (1.02, 0.75), (1.02, 0.99)])
        car.line(m, side, [(-0.05, 0.46), (-0.05, 0.99)])
        car.line(m, side, [(-1.13, 0.98), (-1.12, 0.80), (-0.99, 0.66), (-0.93, 0.46)])
        car.line(m, side, [(0.97, 0.46), (-0.93, 0.46)], 0.012, "plastic", CLAD)
        car.line(m, side, [(0.95, 0.375), (-0.85, 0.375)], 0.016, "alloy", (0.55, 0.56, 0.58), 0.004)
        car.line(m, side, [(1.02, 1.04), (0.0, 1.053), (-1.0, 1.088), (-1.75, 1.115)], 0.009, "chrome", CHROME)
        if side < 0:
            car.line(m, side, [(-1.62, 0.98), (-1.80, 0.98), (-1.80, 0.84), (-1.62, 0.84), (-1.62, 0.98)], 0.004)
        # roof rails on their feet
        x = car.half(-0.6) - 0.32
        rails = [(side * (x - 0.04), 0.12, 1.69), (side * x, -0.12, 1.755, 0.1), (side * x, -1.55, 1.745, 0.1), (side * (x - 0.03), -1.82, 1.65)]
        m.pipe("alloy", (0.30, 0.31, 0.32), rails, 0.022, 8)
        m.box("plastic", CLAD, side * (x - 0.02), side * (x + 0.02), -0.95, -0.80, 1.66, 1.75, 0.012, 2)
    car.door_handle(m, 0.14, 0.95)
    car.door_handle(m, -0.92, 0.96)
    car.mirrors(m, 0.90, 1.17)
    car.wipers(m)
    front(m, car)
    rear(m, car)
    car.plates(m, 0.50, 0.82)
    car.exhaust(m, 0.55, 0.40)
    # the fin on the roof
    m.add(hull([(0, -1.45, 1.72), (0, -1.75, 1.70), (-0.02, -1.70, 1.70), (0.02, -1.70, 1.70), (0, -1.72, 1.81)], 0.006, 1), "coat", BLACK)


def front(m, car):
    # the grille with its bars and bright surround
    low, high = (lambda x: 0.58 + 0.05 * abs(x / 0.46) ** 4), (lambda x: 0.855 - 0.03 * abs(x / 0.46) ** 4)
    car.patch(m, "dark", SOOT, 1, -0.46, 0.46, low, high, 0.009, 14, 5)
    for z in (0.63, 0.69, 0.75, 0.81):
        car.patch(m, "plastic", (0.10, 0.10, 0.11), 1, -0.44, 0.44, z - 0.011, z + 0.011, 0.020, 14, 1)
    car.patch(m, "chrome", CHROME, 1, -0.47, 0.47, lambda x: high(x) - 0.004, lambda x: high(x) + 0.026, 0.022, 16, 1)
    car.patch(m, "chrome", CHROME, 1, -0.055, 0.055, 0.695, 0.765, 0.028, 4, 2)
    for side in (-1, 1):
        # slim headlamps that run round the corner
        a, b = sorted((side * 0.50, side * 0.84))
        lo = lambda x: 0.775 + 0.05 * (abs(x) - 0.50) / 0.34  # noqa: E731
        hi = lambda x: 0.875 + 0.025 * (abs(x) - 0.50) / 0.34  # noqa: E731
        car.patch(m, "plastic", BLACK, 1, a - 0.012, b + 0.012, lambda x: lo(x) - 0.016, lambda x: hi(x) + 0.014, 0.010, 9, 3)
        car.patch(m, "lamp", (0.90, 0.92, 0.94), 1, a, b, lo, hi, 0.022, 9, 3)
        car.patch(m, "chrome", CHROME, 1, a, b, lambda x: hi(x) - 0.02, hi, 0.028, 9, 1)
        # fog lamps in dark corners of the bumper
        a, b = sorted((side * 0.55, side * 0.80))
        car.patch(m, "dark", SOOT, 1, a, b, 0.40, 0.55, 0.009, 7, 2)
        a, b = sorted((side * 0.60, side * 0.74))
        car.patch(m, "lamp", (0.85, 0.86, 0.9), 1, a, b, 0.455, 0.50, 0.020, 4, 1)
    car.patch(m, "dark", SOOT, 1, -0.42, 0.42, 0.37, 0.44, 0.009, 10, 1)
    car.patch(m, "alloy", (0.55, 0.56, 0.58), 1, -0.45, 0.45, 0.335, 0.37, 0.016, 10, 1)


def rear(m, car):
    for side in (-1, 1):
        a, b = sorted((side * 0.52, side * 0.835))
        car.patch(m, "plastic", BLACK, -1, a - 0.01, b + 0.01, 0.905, 1.075, 0.010, 8, 3)
        car.patch(m, "red", (0.55, 0.01, 0.01), -1, a, b, 0.92, 1.06, 0.022, 8, 3)
        car.patch(m, "lamp", (0.9, 0.9, 0.9), -1, *sorted((side * 0.53, side * 0.66)), 0.935, 0.965, 0.028, 4, 1)
        car.patch(m, "red", (0.6, 0.02, 0.02), -1, *sorted((side * 0.55, side * 0.76)), 0.50, 0.535, 0.018, 4, 1)
    car.patch(m, "red", (0.45, 0.01, 0.01), -1, -0.52, 0.52, 1.035, 1.06, 0.016, 12, 1)
    car.patch(m, "chrome", CHROME, -1, -0.05, 0.05, 0.955, 1.0, 0.016, 3, 1)
    car.patch(m, "alloy", (0.55, 0.56, 0.58), -1, -0.45, 0.45, 0.47, 0.54, 0.014, 10, 1)
    # the gate's gap, the spoiler over the window and its stop lamp
    for side in (-1, 1):
        xs = [(side * 0.70, car.end_y(side * 0.70, z, -1) - 0.002, z) for z in (0.66, 0.78, 0.9, 1.0, 1.08)]
        m.pipe("dark", SOOT, xs, 0.005, 5, caps=False, density=0.3)
    m.pipe("dark", SOOT, [(x, car.end_y(x, 0.66, -1) - 0.002, 0.66) for x in np.linspace(-0.70, 0.70, 15)], 0.005, 5, caps=False, density=0.3)
    m.add(hull([(s * x, y, z) for s in (-1, 1) for x, y, z in ((0.66, -1.90, 1.62), (0.66, -1.90, 1.66), (0.60, -2.14, 1.575), (0.60, -2.12, 1.60))],
               0.012, 2), "paint", PAINT)
    m.box("red", (0.6, 0.02, 0.02), -0.14, 0.14, -2.155, -2.13, 1.57, 1.595, 0.006, 1)
    m.bar("rubber", BLACK, (-0.05, -2.24, 1.27), (0.36, -2.17, 1.37), 0.015, 0.02, 0.0)
