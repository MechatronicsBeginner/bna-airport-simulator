"""How one wing of the 737-800 bends: a beam from the side of the body to the tip.

Boeing publishes neither the stiffness nor the swing of this wing. But a wing is built just strong enough, so its skins
work near the same stress along most of the span at the limit load of 2.5 g. That stress and the depth of the wing give the
bending, and the weights give the swing. Prints the rows for data/aircraft/b738.tsv and the shape for b738_joints.json.

    python wing_beam.py
"""
import numpy as np

G = 9.80665
STIFFNESS, STRESS = 71e9, 235e6  # aluminium, Pa: its elastic modulus and what the skins carry at the limit load
LIMIT = 2.5
HALF_SPAN, SIDE_OF_BODY, SWEEP = 34.32 / 2, 1.88, np.radians(25)
LANDING_MASS, MOST_MASS = 62000.0, 79016.0
WING, LANDING_FUEL, FULL_TANK, ENGINE = 4350.0, 2050.0, 3900.0, 3400.0  # kg on one side
ENGINE_AT, TANK_END, AILERON_AT = 4.83, 14.2, 12.3  # m from the middle of the body
BODY_AND_TAIL = 0.92  # what the wing outside the body carries of the weight, after the lift of the body and the push of the tail
SECTION_LIFT = 5.0  # lift for each radian, for the strips of air that calm the swinging

y = np.linspace(SIDE_OF_BODY, HALF_SPAN, 401)
dy = y[1] - y[0]
along = (y - SIDE_OF_BODY) / np.cos(SWEEP)
ds, length = along[1], along[-1]
chord = np.interp(y, [1.88, 5.8, 17.16], [6.4, 4.15, 1.60])
depth = 0.86 * np.interp(y, [1.88, 5.8, 17.16], [0.150, 0.120, 0.105]) * np.interp(y, [1.88, 5.8, 17.16], [5.4, 4.15, 1.60])


def total(line):
    return float(np.sum((line[1:] + line[:-1]) / 2) * dy)


def scaled(line, to):
    return line * to / total(line)


def climb(line):
    return np.concatenate([[0.0], np.cumsum((line[1:] + line[:-1]) / 2) * ds])


def moment(load):
    shear = np.cumsum(load[::-1])[::-1] * dy
    return np.cumsum(shear[::-1])[::-1] * ds


# half ellipse, half chord: the usual guess for how lift spreads over the span
lift_shape = scaled(0.5 * np.sqrt(np.clip(1 - (y / HALF_SPAN) ** 2, 0, 1)) + 0.5 * chord / chord.max(), 1.0)
structure = scaled(chord ** 1.6, WING)
tank = scaled(chord * depth * (y < TANK_END), 1.0)
engine = scaled(np.exp(-((y - ENGINE_AT) / 0.5) ** 2), ENGINE)


def lift(mass):
    return lift_shape * BODY_AND_TAIL * mass * G / 2


worst = moment(LIMIT * (lift(MOST_MASS) - (structure + tank * FULL_TANK / 2 + engine) * G))
thinnest = STIFFNESS * 2 * 0.003 * 0.45 * chord * (depth / 2) ** 2  # skins of 3 mm on a box a little under half a chord wide
beam = np.maximum(worst * depth / 2 * STIFFNESS / STRESS, thinnest)


def bent(load):
    return climb(climb(moment(load) / beam))


if __name__ == "__main__":
    mass = structure + tank * LANDING_FUEL + engine
    shape = bent(lift(LANDING_MASS))
    for _ in range(12):  # a beam loaded by its own swing settles on its slowest shape
        shape = bent(mass * shape / shape[-1])
    swing = 1 / np.sqrt(shape[-1])
    shape = shape / shape[-1]
    at_tip = total(mass * shape ** 2)
    spring = at_tip * swing ** 2
    flying, standing = bent(lift(LANDING_MASS) - mass * G)[-1], bent(-mass * G)[-1]
    weight = -standing * spring / G
    print(f"tip in level flight {flying:.3f} m, standing {standing:.3f} m, {swing / 2 / np.pi:.2f} swings a second")
    print(f"wing_bend_stiffness {spring:.0f} N/m\nwing_bend_mass {at_tip:.0f} kg\nwing_bend_weight {weight:.0f} kg")
    print(f"wing_bend_lift {(flying * spring + weight * G) / (LANDING_MASS * G / 2):.4f}")
    print(f"wing_bend_roll {total(mass * shape * y):.0f} kg m\nwing_bend_aileron {np.interp(AILERON_AT, y, shape) / (2 * AILERON_AT):.4f} 1/m")
    print(f"wing_bend_air {total(chord * shape ** 2) * SECTION_LIFT:.1f} m2")
    share = along / length
    terms = np.c_[share ** 2 - share ** 4, share ** 3 - share ** 4]  # the third number makes the tip exactly 1
    a, b = np.linalg.lstsq(terms, shape - share ** 4, rcond=None)[0]
    print(f"shape {a:.3f} {b:.3f} {1 - a - b:.3f}, off by at most {np.abs(terms @ [a, b] + share ** 4 - shape).max():.4f}; length {length:.2f} m")
