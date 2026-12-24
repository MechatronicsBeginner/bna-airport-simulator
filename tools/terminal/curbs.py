"""The two roads in front of the terminal: where they lie, how high, and what divides them. Measured in the laser scan of 2022.

The upper one, for departures, is a deck on columns and curves round both check-in halls. The lower one, for arrivals, runs under it and
comes out on its east side. tools/ground/build_roads.py leaves this stretch out, tools/vehicles/place_vehicles.py parks cars on it.
"""
import numpy as np
import shapely
from frame import ACROSS, ALONG, own, place
from shapely.geometry import LineString, Polygon

# from north to south
OUTER = [(865, 980), (862, 972), (859, 964), (856.5, 956), (853.5, 948), (851, 940), (848.2, 932), (846.2, 924), (844.8, 916), (842.8, 908),
         (842.2, 900), (843.8, 892), (847.2, 884), (848.2, 876), (850.8, 868), (853.8, 860), (856.2, 852), (858.2, 844), (861.2, 836),
         (883.8, 764), (885.8, 758), (887.8, 752), (889.2, 746), (891.2, 740), (893.2, 734), (894.8, 728), (896.8, 722), (898.8, 716),
         (900.8, 710), (902.2, 704), (904.8, 698), (910.2, 692), (917.2, 686), (924.8, 680), (932.8, 674), (941, 668), (949, 662), (957, 656),
         (964.8, 650), (972.6, 644), (980.4, 638), (988, 632)]
INNER = [(854, 980), (848, 964), (842.5, 948), (839.2, 940), (836.8, 932), (834.2, 924), (831.2, 916), (829, 911), (820, 906), (815, 897),
         (809.5, 880), (811, 866), (813, 838), (816.5, 825), (819, 815), (850, 712), (856.5, 719), (860.5, 709), (863, 707), (869.8, 697),
         (879.5, 689), (891.8, 676.8), (896.0, 675.5), (902.3, 681.0), (909.0, 675.3), (916.5, 669.4), (924.7, 663.2), (932.8, 657.3),
         (940.8, 651.2), (948.8, 645.2), (956.5, 639.3), (964.3, 633.3), (972.1, 627.3), (979.7, 621.4)]
EAST = [(873, 964), (869.8, 948), (866.2, 940), (863.8, 932), (861.2, 924), (858.2, 916), (855.8, 908), (853.2, 900), (853.2, 892), (861.2, 884),
        (863.8, 876), (866.8, 868), (869.2, 860), (871.8, 852), (873.8, 844), (877.2, 836), (899.2, 764), (900.8, 758), (902.8, 752), (905.2, 746),
        (906.2, 740), (908.8, 734), (910.8, 728), (912.2, 722), (913.8, 716), (915.8, 704), (923.8, 698), (931.2, 692), (938.8, 686), (951.2, 680),
        (959, 674), (966.8, 668), (969.8, 662), (974.8, 656), (982.8, 650), (993, 632)]
UPPER_LEVELS = [((861, 980), -12.0), ((854, 961), -10.1), ((848, 941), -9.1), ((842, 922), -8.2), ((836, 903), -7.8), ((891, 698), -7.8),
                ((907, 685), -8.0), ((922, 672), -8.6), ((938, 660), -9.6), ((954, 648), -10.8), ((970, 637), -12.0), ((986, 625), -12.4)]
LOWER_LEVELS = [((873, 964), -11.9), ((869.8, 948), -12.0), ((866.2, 940), -12.1), ((863.8, 932), -12.3), ((856.8, 912), -12.7),
                ((853.2, 892), -12.7), ((866.8, 868), -12.4), ((873.8, 844), -12.4), ((906.2, 740), -12.4), ((915.8, 704), -12.7),
                ((920, 700), -12.7), ((938.8, 686), -12.4), ((951.2, 680), -12.2), ((966.8, 668), -11.7), ((982.8, 650), -11.6), ((993, 632), -12.5)]
UPPER = Polygon(OUTER + INNER[::-1]).buffer(0)
LOWER = Polygon(EAST + [(985, 626)] + INNER[-9:][::-1] + INNER[7:-9][::-1] + [(840, 930), (850, 966)]).buffer(0)
FOOTPRINT = shapely.union_all([UPPER, LOWER]).buffer(0.5, join_style="mitre")

# along the terminal's own axes: the pavement in front of the doors, then a roadway, the island between them, and the second roadway
WALK, FIRST, ISLAND, SECOND, EDGE = 75.0, 89.0, 104.4, 110.2, 121.3
SOUTH_END, NORTH_END = -43.0, 124.0  # of the island
KERB = 0.15
# doors of the hall and crosswalks, metres along the terminal's v; doors of the two check-in halls, along lines with the pavement on their right
DOORS = tuple(-14.0 + 101.0 / 11 * (k + 0.5) for k in range(11))
UPPER_CROSSINGS, LOWER_CROSSINGS = (-14.0, 12.0, 38.0, 64.0, 90.0), (10.0, 66.0)
LOWER_WALK, LOWER_ISLANDS, LOWER_EDGE = 82.5, (91.5, 107.3), 1.9
# where the columns stand that carry the upper road, along u and along v
COLUMN_LINES, COLUMN_ROWS = (79.5, 91.5, 107.3, 119.0), np.arange(-42.0, 112.0, 11.6)
SOUTH_HALL = (((892.0, 673.5), (879.0, 685.0)), ((879.0, 685.0), (868.0, 694.0)), ((868.0, 694.0), (860.4, 703.0)), ((860.4, 703.0), (857.6, 720.6)),
              ((857.6, 720.6), (831.5, 712.6)))
NORTH_HALL = (((803.4, 865.7), (822.3, 927.7)),)


def _along(levels, points):
    line = LineString([p for p, _ in levels])
    at = [line.project(shapely.Point(p)) for p, _ in levels]
    return np.interp(shapely.line_locate_point(line, shapely.points(np.atleast_2d(points))), at, [z for _, z in levels])


def upper(points):
    """Height of the departures road."""
    return _along(UPPER_LEVELS, points)


def lower(points):
    """Height of the arrivals road."""
    return _along(LOWER_LEVELS, points)


def bent(offset, south=None, north=None, step=3.0):
    """A line that runs `offset` metres inside the outer edge of the departures road, from south to north."""
    line = LineString(OUTER[::-1]).parallel_offset(offset, "left", join_style="mitre")
    a = 0.0 if south is None else line.project(shapely.Point(place(100.0, south)))
    b = line.length if north is None else line.project(shapely.Point(place(100.0, north)))
    a, b = min(a, b), max(a, b)
    return np.array([line.interpolate(d).coords[0] for d in np.linspace(a, b, max(int((b - a) / step), 2) + 1)])


__all__ = ["ACROSS", "ALONG", "FOOTPRINT", "LOWER", "UPPER", "bent", "lower", "own", "upper"]
