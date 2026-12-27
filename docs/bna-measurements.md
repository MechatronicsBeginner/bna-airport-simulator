# What was measured of the real BNA, for the terminal, the gates and the tunnel mouth

Sources: laser scan of 2022, NAIP aerial photo of December 3, 2021, four pictures from Peter (aerial and night photo of the terminal front, footbridge, Google Earth
from the north), two Google Street View pictures of the tunnel's east mouth (November 2025). Peter's pictures are copyrighted: sizes, places and colours may be read
from them, but they are never textures. Heights are metres in the game's system (0 = 599 ft).

All of this is built since December 24, 2026: `tools/terminal/` (wave roof, halls, curbs, hotel, garages, concourse D, building site, tunnel mouths, rock walls) and
`tools/ground/concourse.py` (concourses B and C, walls of the T gates). Each file says which of its parts are guesses.

## Axes of the terminal

Origin east 768.0, north 727.0. `u` runs 17 degrees north of east: (cos 17, sin 17). `v` runs across it to the left: (-sin 17, cos 17).

## Wave roof

- u -44 to 161.5, v 2.5 to 72.5, middle line v = 38. Two ridges at v = 18.5 and 57.5.
- Height of the ridges R along u: -44: 8.0, -42: 8.8, -38: 10.3, -34: 11.2, -30: 12.0, -26: 12.4, -22: 12.5, -18: 12.5, -14: 12.35, -10: 12.0, -6: 11.5, -2: 10.9, 2: 10.3,
  6: 9.95, 10: 9.7, 14: 9.7, 18: 9.5, 22: 9.4, 26: 9.3, 30: 9.4, 34: 9.4, 38: 9.5, 42: 9.7, 46: 10.1, 50: 10.4, 54: 10.7, 58: 11.2, 62: 11.5, 66: 11.9, 70: 12.2, 74: 12.6,
  78: 13.1, 82: 13.4, 86: 13.7, 90: 14.1, 94: 14.4, 98: 14.8, 102: 15.1, 106 to 114: 15.4, 118: 15.3, 122: 15.1, 126: 14.8, 130: 14.1, 134: 13.6, 138: 13.1, 142: 12.7,
  146: 12.5, 150: 12.1, 154: 11.3, 158: 11.1.
- Cross-section, metres below R against half = |v - 38|: 0: 0.5; 17.5 to 18.6: 0.85 (gutter, then a step up of 0.85); 19.2: 0; 20: 0.1; 22: 0.5; 24: 1.0; 26: 1.5; 27.2: 1.8;
  27.5 to 28.6: 2.2 (second gutter, a dark line); 28.9 to 30: 1.85; 32: 2.2; 33.5: 2.6 (thin double line); 34.7: 2.95 (edge). The edge drop is 2.85 until u 118, about 2.2
  at 134 to 150, 0.5 at 158 and 0 at the tip, so the east corners sweep up.
- Soffit about R - 3.7, flat across up to half 32.5; from u 138 it tapers to R - 0.35 at the tip. Between half 32.5 and the edge a sloping band with a lamp every 2.41 m.
- Raised flat piece at the east end: u 128 to 158, v 29 to 47, top 13.4, with one long skylight u 128 to 152, v 36 to 39.5; below it a wood slat ceiling, white side walls, cove lights.
- Skylights, teal, about 2 m wide. Whole width (v 20 to 56) at u -34, -26, -19, -12, -5, 1, 34.5, 53.5, 59, 64.5. In three parts (v 22 to 54) at 95, 101, 107. In two parts
  (v 22 to 30, 46 to 54) at 118.5, 124.5. Short at 144.5. Blue round one about u 74, v 38, 7 m across on a low drum.
- Dark exhaust cowls at (u, v) (-13, 20), (-13, 41), (39, 20), (38, 41), (65.5, 20), (65, 41). White walkway lines at about u 46, 71, 116, 122 and along v 19.5, 56.5.
  Light grey seam metal, about (0.78, 0.78, 0.80).

## Glass hall and footbridge

- Side glass walls at v = 10 and 66 from about u 18 to 80, glass from z 5.2 to the soffit, dark grey wall from 0 to 5.2 below it (u 35 to 74). Front at u = 80 (v 10 to 22 and
  54 to 66), glass box in front with its face at u = 87, v 22 to 54, grey door surround "NASHVILLE INTERNATIONAL AIRPORT" at v 33 to 43.
- Lower front wall at u = 75 from v -45 to 108, orange-brown panels, blue sign "SOUTH TICKETING / CHECK-IN".
- Footbridge u 87 to 158: deck 0.4 to 0.8 at u 92 to 112, 1.14 at 138 to 150, 1.32 at 150 to 158, plaza 1.1 to 1.2; v 33 to 43 wide at u 91 to 103, widening to v 29.5 to 45 at u 134;
  glass railing, girder about 1 m deep.
- V struts: lower joints at u 105, 117.1, 128.9, 139.3, 147.5 on the deck's edges; upper joints at u 99, 111.2, 122.9, 133, 142.8 at about v 30 and 46 on the soffit.
  Round metal columns 1.55 m thick at (135, 27) and (135, 49).

## Levels and roofs around it

- Departures deck -7.8 (-8.9 at its south, -9.1 at its north end), arrivals road -12.5, lowest level -16.4. Curb canopies -2.6, narrow island canopy -2.77.
  The game's ground there is -16.4 everywhere, so deck and arrivals road must be meshes.
- Stair tower of glass: corner east 908.7, north 741.8; u 138.9 to 143.4, v -27 to -18, z -12.5 to about 1.6.
- Hotel podium: west face u = 145.2, v -27 to -43, three rows of upright metal fins (-2 to -5, -5.3 to -8, -8 to -10.4), concrete band and railing up to about 0.
- Hotel `b4391` (east 910 to 992, north 718 to 793): slab of about 14 floors above the plaza, white with a regular grid of square windows, dark-grey stair tower at the east end,
  glass top floor at the west end, white penthouses, dark base.
- Office block: white roof 11.46, penthouse 15.92, two dark-green glass floors, garage below with level concrete bands and plants.
- Garages: `b3124` roof 8.9 (west edge) to 10.3 in stepped white sheets, `b3695` sheets -2.8 to -3.0, `b5143` top 8.6 with its round ramp tower 11.55 near (932 to 965, 690 to 720),
  open deck with cars further north beside the round ramp tower at about (945, 1125). Garage deck 1.31.
- Halls: south check-in -1.27, north check-in -1.29, centre north -3.26, north-west and south-west blocks 3.38, strips beside the wave 1.13, front strips 0.10, six-sided pavilion -0.91,
  plaza garden 1.2 with two white slotted canopies at 7.54, triangular roof -0.34 with three blue skylights, root of B -4.06, root of C -3.42, root of D 0.62 and -2.33.
- Corners of the north-west block: (682.5, 856.3), (715.8, 841.7), (723.3, 838.3), (740, 831.7), (744.7, 819.2), (750, 803), (753.3, 793.3), (707.5, 776.7).

## Concourses (B and C are built this way)

- Ramp level -12.7 around A to D. Above the ramp at B: lower edge of the upper wall 3.05, window sill 4.25, head 7.10, roof 8.65, parapet 9.30. C about 0.55 higher. D's roof 13.3.
- Bays of 30 ft. Roofs dark green-grey with a pale edge, pale joint covers 73 m apart, teal skylight boxes of 10 by 5 m in pairs, round teal domes at C.
- Concourse A closed in autumn 2025 and is being torn down; the new one opens on July 11, 2028. Concourse D's extension opened on July 8, 2025 (gates D7 to D11, round node with a flat
  disc roof over a dark glass band, building `b3367`).

## Gates on the airport's own map

`gates.tsv` carries the airport's own numbers since December 24, 2026. A screenshot of map.flynashville.com, 1594 points wide, fits the game's metres with
x = 1.4014 east - 215.03 and y = 1428.29 - 1.4014 north; its labels lie about 2 m west and 4 m south of the gates.
These points are the **doors in the wall**, not the places where planes stand. See the next section.

- T1 to T6 along the west wall of the terminal, from (748, 645) to (682.5, 856.3); C1, C2, C14 to C26 without the satellite; satellite C4 to C11; D1 to D11; B1 to B11.
  The map hides the labels of B7, B8 and B10, so their numbers follow from their neighbours.
- D7 to D11 opened on July 8, 2025. Bridge roots: D6 (1081.9, 458.2), D7 (1085.2, 422.1), D8 (1087.4, 389.9), D9 (1075.7, 309.9), D10 (1061.3, 268.2), D11 (1038, 234.3).
- A new concourse A with 16 gates opens on July 11, 2028. Its outline on the map stands in `tools/terminal/concourse_a.py`.

## Where planes really stand

`data/airport/measured_stands.tsv` holds nose, heading, aircraft door and bridge joint for 50 gates. Measured on December 25, 2026:

- B, C and D1 to D5: laser scan of 2022 (its brightness shows reflective paint, its heights show jet bridges and parked aircraft) together with the aerial photo of
  December 3, 2021 before it was cleaned. Good to about 0.5 m, at gates without a plane in the scan to 3 m. Peter's aerial picture of late 2023 confirms them:
  planes at D2, D4, C2, C3, C23, C24 and C14 to C16 stand within about 2 m of these places.
- Satellite C4 to C11 and T1 to T6: Peter's aerial picture of late 2023, camera solved. Satellite 0.3 to 1 m, T about 5 m.
- D6 to D11 are newer than every source. Their stands are a layout by Claude that fits the building.
- Real bridges reach 18.4 m (B7) to 38.1 m (D1) from the wall to the docked cab. At rest the cab stands on average 7.7 m further left and 2.5 m further
  forward than the aircraft's door.
- The painted number box marks the start of a straight lead-in line. Places in metres east and north: B3 (649.9, 976.2), B4 (585.9, 839.2), B5 (601, 987),
  B6 (534, 846.4), B7 (558.5, 1000.7), B8 (471.1, 859.6), B10 (458, 923), B11 (472.9, 971.4), C1 (831.9, 594.2), C2 (809, 572), C3 (790, 535), C14 (596.5, 540.9),
  C15 (584, 487.2), C16 (619, 446), C17 (652.9, 416.8), C18 (684.8, 388.9), C19 (716.6, 361.8), C21 (748.2, 333.9), C22 (831, 462.5), C23 (786, 308.5),
  C24 (868.5, 430), C25 (849.3, 308.3), C26 (898, 390.5), C27 (886.9, 338.1).
- T1 to T6 have their own axes: corner (748.3, 646.7), u northwards along the wall (-0.2991, 0.9542), o out of the wall (-0.9542, -0.2991). Aircraft middle line u, nose o:
  T1 20.5, 22.0; T2 74.4, 25.5; T3 104, 32; T5 144.2, 28.5; T6 187.5, 33. No bridge at T4 in that picture. T2 and T3 lie 30 m apart, so only one can be used.
- Seen in 2022 but not on today's map: B9 with its line from (499.1, 1018.8) to (520.7, 956.2), a gate on B's south wall near (649, 866), three west of C's root with
  doors at (737, 639), (712, 601) and (704, 576).

## Satellite concourse and its raised bus stop

From Peter's six pictures of December 25, 2026 (aerial picture, buses at the stop, bus from ahead, bus at Concourse C) and the laser scan. Built by
`tools/terminal/satellite.py`, the road's heights are in `data/airport/bus_ramp.tsv`, everything asks `tools/ground/bus_lane.py`.

Axes: corner (479.60, 267.40). `s` runs along the south-west wall towards the south-east: (0.72765, -0.68595). `y` runs out from that wall to the south-west:
(-0.68595, -0.72765).

- Building: s 0 to 248.5, y 0 to -21.9. Roof -0.46, floor -7.60, ground beside it -11.4 to -12.4. Side of the gates: four rows of panes of 1.11 m on 3.05 m wide
  modules, five rows of panels above, a light band 1.2 m high below, columns 0.68 m thick about 9.15 m apart. North-west end: narrow strip of glass, "C4", one
  window from y -15.7 to -12.65, walkway at y -18. South-east end: window from y -21.7 to -16.3, walkway at y -13.6, stairs outside. South-west wall: flat panels
  without windows, small lamps. Numbers at s 21.6 (C5), 61.4 (C6), 96.5 (C7), 151.4 (C8), 196 (C9), 235.9 (C10). Masts at s 9.3, 55.2, 101.1, 147.0, 192.9 and
  238.8, 6.25 m above the roof.
- Raised road: level from s 85 to 175 (road -7.75, platform -7.60). North-west ramp from s -12 (-12.31), 4.7 %. South-east ramp to s 256 (-11.48), 4.6 %. Outer
  wall with its inner face at y 18.0, parapet 1.07 m. Inner parapet 0.4 m thick with its face at y 9.65, s -12 to 66 and 183 to 256. Kerb at y 4.1 from s 89 to
  158, tapering to (72, 9.9) and (181, 10.2). White dashes at y 14 every 12 m. Canopy s 86.5 to 160.5, out to y 5.7, underside -4.02, top -3.56. Two buses stood
  at s 128.5 to 140.3 and 145.5 to 157.4, y 4.4 to 7.1, looking to the south-east.
- Around it: buses parked at (-48.2, -0.1), (-40.8, 0.6), (-49.5, -12.1), (-45.6, -15.7), heading 184.3; the pavement's west edge at s -74 with a two-lane road
  between s -74 and -65; yards with machines at s 195 to 207 and 38 to 60; a container at s 252 to 258; office trailer (318, -43 to -23), shed (317 to 327,
  -6 to 10); about 12 parked cars at s 258 to 275, y -22 to 6; fence at y 23, drain line at y -81.
- Not in any picture: the middle of the ground under the building. Which way the buses go round is read from Peter's words: up the north-west ramp, stops, down
  the south-east ramp, round the turning loop, back over the platform's outer lane, down again.

## The bus

COBUS 2700S: 11.99 m long, 2.69 m wide, 3.10 m high, axles 5.79 m apart ([source](https://cptdb.ca/wiki/index.php/Cobus_Industries_COBUS_2700s)). Everything else is
measured in two of Peter's pictures, number 03 from the left and number 09 from the right. Their cameras were worked out together, with the same points on both sides of
the bus; the two agree within 3 cm. Built by `tools/workshop/models/cobus.py`. Metres ahead of the middle / above the ground, x from the middle line:

- Front end 5.995, front axle 3.38, rear axle -2.41, skirt 0.27, waist 1.05, white band along the roof 2.455 to 2.57, roof 2.685. The wheel arch is upright beside
  the wheel (2.88 and 3.925) and flat above it (1.02).
- Doors on both sides: -0.20 to 1.20 and -5.22 to -3.82, 2.25 high. Their middle lies 2.01 behind the bus's middle.
- Driver's door 4.60 to 5.525, handle 4.72/0.957, window 4.71 to 5.40 by 1.26 to 1.90, gutter at 1.955. White lamp 4.715 to 4.895 by 2.26 to 2.385.
- White step over the front wheels from 2.53, 1.22 high, falling to 1.14 at 4.60 and 1.06 at 5.525. The white band comes down in front of the driver's window:
  inner edge (4.94, 2.44), (5.11, 2.36), (5.20, 2.225), (5.365, 1.825), about 0.11 wide.
- The front leans back: in the middle 5.995 up to 0.98 high, 5.745 at 1.50, 5.485 at 2.0, 5.25 at 2.405; at the sides 5.525, 5.495, 5.395, 5.262 (2.35). Glass from
  1.20 to 2.275. The roof is black from 4.60 on.
- Lamps, right half (x/height): (1.345, 1.14), (1.17, 1.066), (0.985, 0.679), (1.22, 0.719), (1.333, 0.95). Grille frame (1.117, 1.012) to (0.966, 0.728), its middle
  0.987 to 0.625. Bumper's middle 0.585 to 0.42.
- Mirror arm: root 4.96/2.30, 0.13 thick, bend at 5.90/2.19; housing 0.46 high, 1.36 to 1.39 beside the middle line, foot 5.93/1.765.
- Driver's cooling unit on the roof: 3.42 to 4.80, half 0.50 wide, 0.17 high, round nose with openings, one fan of 0.16 at 4.43. Amber lamp in the middle at 4.85.
- Lettering: "BNA Nashville International Airport" 3.30 wide between the doors, "ABM" 1.16 wide on the driver's door, number at 5.36/0.97 and on the front corners at
  x 1.075, "BNA" 0.62 wide over the glass, red and white stripes on the corners at 0.49 to 0.60.
- Colours: white and black, gold (228, 172, 62) and navy (36, 74, 128) for the airport's name.
- Not in any picture, so designed by us: the tail, the underside, nearly all of the inside, and that the leaves of the doors turn into the bus.

## Bus stop at Concourse C

Not built yet: the present hall (`tools/workshop/models/bus_station.py`, `hall()` in `tools/ground/place_stations.py`) follows an article and looks different. Measured in
Peter's picture 3 (bus 09, its left side to the building) and in the aerial picture 5. The camera of picture 3 can be worked out in two ways that differ by up to
10 %, so take these numbers as good to about 10 %. Metres from the middle line of the bus towards the building / above the pavement:

- The pavement is flush: a white stripe 0.2 wide at 1.6 to 1.8 between two dark bands, then the walkway without a kerb. No yellow strip.
- Yellow posts at 2.05, 1.04 high, 1.3 apart. Behind them, in front of the window bay ahead of the door, a steel railing at 2.45, 1.0 high, posts 1.05 apart, five
  thin wires.
- The wall stands at 4.0 to 4.5. Along it in turn: pillar of metal panels 0.5 wide, door bay 4.0, pillar 0.5, window bay 4.05 to 4.4. So 4.6 fits as the distance
  between pillars.
- Door bay: opening 2.1 high in its middle, about 2.0 wide, two leaves that slide behind side panes of 1.05. Wide grey aluminium frames, glass from 0.3 to 1.95 with a
  rail at 1.05 to 1.2. Above the opening a small black sensor, a ribbed housing up to 2.45 to 2.6, then large panels up to the canopy.
- Window bay: two panes wide, on a concrete base 0.2 high. Rails at 0.3, 1.0, 1.72, 2.43 and so on every 0.71 up to the canopy. Pale yellow light and a pale yellow
  wall behind the glass, people walking along it.
- A black loudspeaker on every second pillar, 0.45 high, 0.36 wide, foot at 2.2 to 2.4. A small white box with a blue plate on the pillar beside each door, at 2.15 to 2.5.
- Canopy without columns: underside about 3.7, a metal edge in two steps 0.45 high with joints, its front about above the bus's side (1.0, give or take 0.5). On top a
  pale, stained membrane that meets the wall at 4.2 to 4.4 under a flashing 0.2 high. Two roof drains near its front end. Grey panels below.
- Above the canopy an upper wall of large pale panels: upright joints every 2.45, a level joint 0.7 to 0.9 above the flashing.
- On the road a white line close to the bus on its other side, at 1.35 to 1.6, and a double white line at 4.6 to 5.0, both with dark edges.

From the aerial picture, in the hall's axes (`data/airport/bus_stations.tsv`: x to the right, y out), after its camera was set right on the concourse's roof edges in the
laser scan, good to about 1 m: canopy, walkway bridge and ground plan are where they stand now. The hall itself is higher than the canopy: x -14.8 to about 11, y -7 to 7,
roof at 6.0 with machines at (-8.3, 5.8) and (-2.4, 5.8). The tower begins at x 11.3, not at 6.9, and ends at 23.8, roof 9.4 to 9.8.

Our ground rises along the hall by 1 %, from -0.2 at x -17 to +0.27 at x 24 against the hall's zero height. A flush walkway has to follow it.

## Concourse D

- Scan of 2022, heights above its ramp: main band over the gates 13.4; strip behind it 10.4 with a raised edge at 11.5; block right across at 16.8 with the corners
  (952.7, 577.2), (978.0, 605.9), (1006.0, 581.5), (979.7, 553.0). Its axes: origin (895.6, 635.1), along (0.7494, -0.6620), across (0.6620, 0.7494).
- The extension is newer than the scan. Only its outline is known, with the round hall around (1067, 248), radius about 30.9.

## Garages

- South garage `b5143`: open top deck at 8.5, ground -14.8, corner tower at (948.5, 705) with a flat round roof at 11.55, radius about 15.7.
- North garage `b3695`: white sheets at -3.25 to -2.75 over its southern part, open deck at -10.7 in the north. Round ramp tower north of it: middle about (946, 1125), radius
  about 21, hole about 5.5; its top turn climbs from -11.0 (at 225 degrees) to -7.5 (at 0) and stays at -7.4 from 270 to 360 degrees.

## East mouth of the Murfreesboro Pike tunnel

Axes of `tools/ground/build_tunnel.py`: corner (-676.4, -1436.2), s along (0.88735, -0.46110), t across to the south. At s = 307.6:

- Parapet top -4.7 to -5.1 (south), -3.4 to -4.0 (north); line under the parapet -6.3 to -6.8; beam band top -7.6 at the walls, -7.1 in the middle; beam bottom -8.9 at the walls,
  -8.6 in the middle, so about 5 m clear; pier t -0.65 to 0.2, foot -13.06; fence top -2.3.
- South block, inner face (t 17.2): louvres s 321.1 to 317.4, 316.6 to 312.9, 312.1 to 308.4, z -5.2 to -6.8; roller door s 316.5 to 313.1, from z -10.2 down.
- North block, inner face (t -17.2): louvres s 309.8 to 313.2, 314.0 to 317.6, 318.3 to 321.9, z -5.1 to -7.5; roller door s 314.6 to 317.5, from z -10.1 down.
- South front (s 321.8): louvres t 18.0 to 21.1 and 22.1 to 25.3, z -5.2 to -6.9; steel door t 18.2 to 19.1, z -11.5 to -13.84.
  North front (s 322.7): louvres t -17.9 to -21.0 and from -21.95 on, z -5.1 to -6.9; door t -18.1 to -19.1, z -11.5 to -13.7.
- Lamps on the walls at z -9.4 every 12.5 to 15 m, on the middle wall z about -8.5 every 20 m.
- Low annexes in front: south t 21 to 28.4, north t -21.5 to -27.5, top -10.0 to -10.5; grey electrical box t -20.1 to -22.1, z -11.7 to -14.0.
- Paint at s 325 to 331: double yellow at t 1.44/1.69 and -1.15/-1.48 with hatching between, white edge lines t -12.24 and 9.74, kerbs -12.9 and 12.1. Three lanes each way, sidewalks,
  rust streaks, layered limestone cuts that are higher on the north side, a wooden pole on the north side.

## Rock cut of Murfreesboro Pike

In the tunnel's axes, from the laser scan (`tools/ground/pike_rocks.tsv`, a row every 2 m): cliffs stand only east of the tunnel, s 326 to about 550 on the north side and to about
360 on the south side at full height. Their foot is about 20 m from the middle of the road, the edge 0.5 to 1.5 m behind it. The first lift is 8 to 9 m high near the tunnel and 2 to 3 m
at the far ends. On the north side a second lift of about 2.5 m follows behind a bench 3 m wide between s 364 and 442. The rock is grey to tan limestone in level beds with thin dark
seams, a ragged top and fallen blocks at the foot. West of the tunnel there are only grass slopes of about 1 in 3. The first wooden pole stands at about s 347.6, t -17.1, 13 m tall.
