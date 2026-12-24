"""Hoses that connect a parked 737: air from the unit under the jet bridge, fuel from the truck.

world/vehicles/hose_view.gd lays them along the ways in assets/vehicles/hoses.tsv: `air_hose` is one short piece of many, `air_cuff` the
coupling at its upper end and `fuel_nozzle` what locks the fuel hose to the wing.
"""
from fittings import *  # noqa: F403
from bench import Model

from jet_bridge import hose

YELLOW_CLOTH = (0.80, 0.52, 0.07)
PIECE = 0.11  # metres of hose in one piece, two ribs
AIR = 0.165  # radius


def build():
    return [air_hose(), air_cuff(), fuel_nozzle()]


def air_hose():
    m = Model("air_hose", 256)
    m.stands = False
    m.add(hose([(0, 0, 0), (0, PIECE, 0)], AIR, PIECE / 2, 16, 0.085), "cloth", YELLOW_CLOTH)
    return m


def air_cuff():
    """Zero is the hose's end, z points on into the aircraft."""
    m = Model("air_cuff", 512)
    m.stands = False
    m.add(turned([(0.135, -0.30), (0.172, -0.29, 0.01), (0.176, -0.20), (0.150, -0.18, 0.01), (0.146, -0.03), (0.158, -0.02), (0.158, 0.02, 0.006), (0.120, 0.025)], 24),
          "coat", BLACK)
    m.add(turned([(0.177, -0.262), (0.186, -0.258, 0.004), (0.186, -0.238, 0.004), (0.177, -0.234)], 24), "zinc", ZINC)
    for k in range(4):
        turn = math.tau * (k + 0.5) / 4
        c, s = math.cos(turn), math.sin(turn)
        with m.frame(at(c * 0.150, s * 0.150, -0.09, (0, 0, math.degrees(turn)))):
            m.box("alloy", (0.66, 0.67, 0.68), -0.004, 0.030, -0.022, 0.022, -0.045, 0.075, 0.008, 2)
            m.pipe("coat", RED, [(0.026, 0, 0.02), (0.050, 0, 0.005, 0.01), (0.050, 0, -0.085)], 0.008, 8)
    # two carrying loops
    for s in (-1, 1):
        m.pipe("cloth", BLACK, [(s * 0.172, 0.05, -0.27), (s * 0.235, 0.03, -0.235, 0.03), (s * 0.235, -0.03, -0.235, 0.03), (s * 0.172, -0.05, -0.27)], 0.009, 6, density=0.5)
    return m


def fuel_nozzle():
    """The pressure nozzle locked to the wing, with the open lid of the fuelling panel. Zero is the wing's skin, the hose comes in at the bottom."""
    m = Model("fuel_nozzle", 512)
    m.stands = False
    m.add(turned([(0.0, -0.37), (0.050, -0.36, 0.01), (0.054, -0.27), (0.060, -0.255, 0.01), (0.060, -0.15), (0.088, -0.13, 0.012), (0.092, -0.035, 0.008), (0.080, 0.0), (0.0, 0.0)], 24),
          "alloy", (0.74, 0.75, 0.77))
    m.add(turned([(0.093, -0.108), (0.103, -0.100, 0.006), (0.103, -0.062, 0.006), (0.093, -0.052)], 24), "rubber", RED)
    m.add(turned([(0.0, -0.46), (0.044, -0.455, 0.005), (0.046, -0.36), (0.0, -0.355)], 16), "zinc", ZINC)
    for s in (-1, 1):
        m.pipe("coat", BLACK, [(s * 0.078, 0, -0.045), (s * 0.170, 0, -0.050, 0.035), (s * 0.170, 0, -0.170, 0.035), (s * 0.058, 0, -0.200)], 0.013, 10)
    m.pipe("steel", STEEL, [(0, 0.06, -0.21), (0, 0.13, -0.225, 0.02), (0.02, 0.17, -0.31)], 0.009, 8)
    m.add(slab(rounded(rectangle(-0.16, -0.12, 0.16, 0.12), 0.02), 0.012, 0.004, 2), "paint", (1, 1, 1), at(0.0, 0.215, -0.115, (80, 0, 0)))
    return m
