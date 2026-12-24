"""Single pieces of baggage that move: a loader takes them from a cart, the belt carries them up into the hold.

Each lies flat around its own middle, its long side ahead (y).
"""
import random

from bench import Model, at

import cart

SIZE = {"bag_black": (0.44, 0.25, 0.64), "bag_navy": (0.42, 0.24, 0.60), "bag_grey": (0.45, 0.26, 0.66), "bag_wine": (0.40, 0.23, 0.56),
        "bag_teal": (0.40, 0.24, 0.55), "bag_duffel": (0.36, 0.30, 0.62)}
LOOK = {"bag_black": (cart.BLACK_BAG, "hard"), "bag_navy": (cart.NAVY, "soft"), "bag_grey": (cart.GREY_BAG, "smooth"), "bag_wine": (cart.WINE, "soft"),
        "bag_teal": (cart.TEAL, "hard"), "bag_duffel": (cart.OLIVE, "duffel")}


def build():
    return [bag(name) for name in SIZE]


def bag(name):
    m = Model(name, 256)
    m.stands = False
    wide, thick, long = SIZE[name]
    color, style = LOOK[name]
    rng = random.Random(name)
    if style == "duffel":
        with m.frame(at(0, 0, 0, (0, 0, 90))):
            cart.duffel(m, long, wide, thick, color, rng)
    else:
        with m.frame(at(0, 0, 0, (90, 0, 0))):
            cart.suitcase(m, wide, thick, long, color, style, rng)
    return m
