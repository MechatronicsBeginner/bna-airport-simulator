"""Writes assets/buildings/stands.tsv, the table of stands that everything else reads, from the measured stands.

python tools/ground/place_stands.py     run from the repository, after a change of data/airport/measured_stands.tsv and before all other tools
"""
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "ground"))
import bridge_way  # noqa: E402

NOSE_GAP = 9.7  # metres from the nose to the point in the table. All tools count from that point

rows = []
for r in bridge_way.table("data/airport/measured_stands.tsv"):
    turn = np.radians(float(r["heading"]))
    rows.append("%s\t%.2f\t%.2f\t%.2f\n" % (r["gate"], float(r["nose_east"]) + np.sin(turn) * NOSE_GAP, float(r["nose_north"]) + np.cos(turn) * NOSE_GAP, float(r["heading"])))
with open(REPO / "assets" / "buildings" / "stands.tsv", "w") as file:
    file.write("# Where aircraft park: the point 9.7 m ahead of a 737-800's nose and the direction the nose points. Made by place_stands.py; do not edit.\n")
    file.write("gate\teast [m]\tnorth [m]\theading [deg]\n" + "".join(rows))
print(len(rows), "stands")
