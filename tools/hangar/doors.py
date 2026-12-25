"""Where the 737-800's doors are: metres towards the tail and up in the model's own axes (its nose tip is at -19.83).

Behind the nose and in width the cargo doors follow Boeing's airport planning manual for the 737 (section 2.7.8): middles 8.54 and 27.95 m
behind the nose, 1.22 m wide. Standing on its wheels, the lower edges are at the heights of its section 2.3.4.
"""

# kind, front edge, lower edge, rear edge, upper edge; the same on both sides
DOORS = (("door", -15.07, 0.11, -14.21, 1.75), ("door", 11.66, 0.02, 12.52, 1.66), ("exit", -3.18, 0.52, -2.74, 1.32), ("exit", -2.44, 0.52, -2.00, 1.32))
# only on the right side
CARGO = ((-11.90, -1.17, -10.68, -0.20), (7.51, -1.04, 8.73, -0.09))
CORNER = {"cargo": 0.09, "door": 0.13}

# The doors that open while the aircraft is served: the edges, the radius of the corners and the side, 1 for the right one and -1 for the left one.
OPENINGS = {"hold_front": (*CARGO[0], CORNER["cargo"], 1), "hold_rear": (*CARGO[1], CORNER["cargo"], 1),
            "galley_front": (*DOORS[0][1:], CORNER["door"], 1), "galley_rear": (*DOORS[1][1:], CORNER["door"], 1),
            "entry_front": (*DOORS[0][1:], CORNER["door"], -1)}
