# Job 09: ramp equipment at finished quality

Peter called the old ground vehicles "pretty terrible": boxes of about 1,000 triangles with flat colours. This job replaces them with models that
hold up when the camera stands two metres away. `tools/workshop/models/tug.py` is the standard. Read it first, together with
`tools/workshop/bench.py` (shapes) and `tools/workshop/fittings.py` (wheels, lamps, seats, bolts, vents, rails). Look at its picture:
`/mnt/project-files/look/workshop/tug.jpg`.

## How a model is made

- One file per vehicle in `tools/workshop/models/`, with `build()` returning a `Model` or a list of them. Split it into functions by region.
- Axes while building: x right, y forward, z up, metres, wheels standing on z = 0, origin in the middle of the length.
- Every edge is rounded: 3 to 5 mm on plates, 10 to 30 mm on pressed panels and plastic. Nothing has a razor edge.
- Panels are separate parts with gaps of 4 to 8 mm between them, or stand proud of the frame by a few millimetres. Doors get hinges and latches.
- Thin things are thin: sheet metal 2 to 4 mm, frames from square tube, hoses and cables that sag.
- Use the materials: `paint` takes the colour of each copy (build it with white), `coat` is fixed paint, then `plastic rubber steel zinc chrome
  lamp red amber vinyl tread hazard concrete screen cloth alloy dark`. `dark` is for what lies behind grilles.
- Labels come from `labels.py` with `m.label(name, where, way, width)`. Do not add labels, so that two helpers do not collide. If one is missing,
  say so in your report.
- Windows go to `node="glass"` and there must be something to see behind them: seats, a dash, a steering wheel.
- 25,000 to 70,000 triangles. The engine makes the versions for farther away. Repeated parts go in as `copies=[...]`, which share their wear map.
- `Model(name, 1024)` for small things, 2048 for trucks.

## Build and look

```
/tmp/venv_bpy/bin/python tools/workshop/make.py . NAME                      # 20 to 60 s, writes assets/kit/NAME.glb and NAME_wear.png
/tmp/venv/bin/python -I tools/workshop/import_settings.py .                 # once for each new model
/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64 --headless --path . --import  # 10 to 30 s
tools/render.sh 1200x800 res://tools/look/studio.tscn what=kit quick=1 "models=NAME:X,Z,HEADING,RED,GREEN,BLUE,AGE" \
	"eyes=PICTURE:X,Y,Z,X,Y,Z,LENS" out=/tmp/work/HELPER                    # about 25 s; eye point, point looked at, lens in degrees
```

In the studio x is right, y up, z towards the viewer. Heading 180 turns the vehicle's front to the viewer, AGE runs from 0 new to 1 worn out.
Leave out `quick=1` only for the last pictures. Run one Godot at a time.

## What to check in every picture, as a strict art director

1. Would somebody who works on a ramp recognise the machine and its use at once? Are the proportions right against the sizes below?
2. Does anything float, poke through something else, or end in the air? Does every bar have something it is fixed to?
3. Are there large empty surfaces? Real machines have seams, access doors, bolts, labels, hoses, lamps and handles there.
4. Does the outline have something fine in it: rails, mirrors, beacons, hoses?
5. Look from behind, from below the waist and into the cab, not only at the pretty side.

Make at least three rounds of pictures and corrections for each vehicle. The first round is never good enough.

## Card A: belt loader, baggage cart, small things

- `belt_loader`: the kind used at every US gate. Overall 8.2 m long, 2.1 m wide. Low chassis about 4.3 m long, wheelbase 2.4 m, wheels 0.70 m high,
  body 0.75 m high with an engine box, the driver sitting low at the front left beside the belt (seat, wheel, small dash, no cab), steps of tread
  plate. Above it the belt frame, 8.0 m long and 0.95 m wide with a black rubber belt 0.61 m wide (ribbed crosswise every 0.3 m), rollers at both
  ends, side guards 0.15 m high, a folding handrail along the left side, bumpers of black rubber at the front end, control boxes at both ends.
  Hydraulic arms carry it. Working pose: front end of the belt at 1.45 m, back end at 0.75 m. Write the belt frame as a function of these two
  heights and make a second model `belt_loader_low` with the belt lying nearly flat on the chassis (front 1.05 m, back 0.60 m) for driving.
- `cart`: four-wheeled baggage cart, body 3.2 m long, 1.5 m wide, 1.95 m high, floor at 0.50 m. Frame of square tube, steel floor, roof of
  corrugated sheet, solid back wall in the middle or a shelf, blue vinyl curtains rolled up or pushed aside on both long sides, solid rubber wheels
  0.40 m high, front axle on a turntable, drawbar 0.9 m long at the front, hitch at the back. About 25 bags inside: suitcases with rounded edges,
  handles and small wheels, soft bags, a box or two, in quiet real colours (black, navy, grey, dark red, olive, one bright one). Bags lie and stand
  as people throw them in, touching each other. Second model `cart_empty` without bags and with the curtains closed.
- `cone`: 0.71 m, orange with two white reflecting collars and a black foot, scuffed. `chocks`: two rubber blocks 0.40 m long joined by a rope,
  yellow with black. Both 512 maps and at most 4,000 triangles.
- `extinguisher_cart`: red wheeled fire extinguisher, 1.4 m high, two wheels 0.40 m, hose on a hook, as it stands at US gates. At most 15,000.

## Card B: trucks with a shared cab

- `truck_cab.py`: functions for a tilt cab of the size of an Isuzu NPR (cab 2.05 m wide, 1.75 m high, 1.75 m long, floor 0.75 m above ground,
  large windscreen, doors with windows, handles, mirrors on arms, grille, bumper, headlamps, wipers, seats and a wheel inside), the ladder frame,
  wheels 0.80 m high (single in front, double behind), fuel tank, battery box, exhaust, mudguards, tail lamps. Both trucks use it.
- `fuel_truck`: refueller of 5,000 US gallons for narrow-body aircraft, 9.6 m long, 2.5 m wide, 3.2 m high. White tank with rounded-rectangle section
  and stiffening rings, manholes, walkway and folding rails on top, ladder, pump cabinet behind the cab or at the side with meters, gauges, valves,
  two reels with black hose and nozzles, bonding cable reel, emergency shutoff. Labels: jet_a (large), flammable, no_smoking, placard_1863 on all
  four sides, fuel_name, unit_fuel.
- `catering_truck`: high-lift truck for the service doors, 8.4 m long, 2.45 m wide. White box body 5.9 m long and 2.3 m high with rib lines, rear
  roll-up door and front door, on scissor arms with hydraulic cylinders, front platform with folding rails and rubber bumper that reaches over the
  cab to the aircraft, two pairs of stabilisers. Working pose: box floor and platform at 2.75 m. Write the lift as a function of that height and
  make a second model `catering_truck_low` with the box down on the frame (floor at 1.25 m) for driving. Labels: catering_name on both sides,
  unit_catering, stand_clear, clearance.
