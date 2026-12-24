# Job 10: the last old vehicles

The gate has finished models now, and the old boxes stand out beside them: cars and shuttle buses at the terminal's curb, and stairs, vans, fire
trucks, deicers and lavatory trucks on the ramp. This job replaces them. Read `docs/jobs/09-ramp-equipment.md` first: how a model is made, how to
look at it, and what an art director asks all apply here. `tools/workshop/models/fuel_truck.py` with `truck_cab.py` is the standard for trucks,
`cobus.py` for a bus with windows, seats and doors. Look at their pictures in `/mnt/project-files/look/workshop/` and
`/mnt/project-files/look/people/1-cobus.jpg`.

## What is new since card 09

- The finished file is `assets/kit/NAME.res`, made by `pack.py` after `make.py`. The whole way for one model:

```
cd WORKTREE/tools/workshop && /tmp/venv_bpy/bin/python make.py ../.. FILE:NAME                      # writes out/NAME.glb and assets/kit/NAME_wear.png
cd WORKTREE && /tmp/venv/bin/python -I tools/workshop/import_settings.py .
/tmp/venv_bpy/bin/python tools/workshop/pack.py . /tmp/godot_bin/Godot_v4.8-stable_linux.x86_64 NAME  # simpler versions for the distance
/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64 --headless --path . --import
```

- Wheels that roll: `m.turns(place, radius, width)` for each wheel, as in `tug.py` and `cobus.py`.
- Never put two faces a few millimetres apart, they flicker from afar. Split the shape, or let things stand out by 8 mm and more.
- Seen from 50 m, relief thinner than 60 mm breaks into dots. Give each vehicle clear large shapes first, then the fine things.
- Labels that are ready: `fire_name unit_fire crew_name ops_name lavatory_name deice_name shuttle_name shuttle_sign number_plate`, and all older ones.
- The name of a model must be the old vehicle's name, because it then replaces the old one everywhere by itself. Keep its size and its origin:
  the middle of its length on the ground, front towards +y while building.
- Tyres touch z = 0. Nothing lies below it.

## Car bodies

A car lives from its reflections, so its skin has to be smooth and tight, never a stack of boxes:

- Build the body as one closed skin: a loft along the length through 14 or more sections, or a coarse cage with a subdivision modifier (levels 2).
  The section leans in above the shoulder line. The shoulder line runs from the headlamp to the tail lamp without a kink. Seen from above, the nose
  and the tail are curved, not straight.
- The cabin is a second skin with raked windscreen and rear window, pillars in body colour or black, and a roof with crown.
- Then cut: round wheel arches with a lip, 4 mm gaps for doors, bonnet, boot and fuel flap, a dark grille with bars, lamps with a lens and a
  reflector behind it, bumpers with black lower parts, door handles, mirrors, wipers, side sills, number plates, exhaust. Black arch liners
  behind the wheels, so that nobody looks through the car.
- Glass goes to `node="glass"`. Inside: dash, steering wheel, seats with headrests, dark floor. Dark tint for the rear windows of the SUV and the van.
- Wheels: tyre with a rounded shoulder and tread, alloy rim with 5 to 10 spokes, brake disc behind it.
- 20,000 to 35,000 triangles for a car, wear map 1024. A car is younger than a tug: keep the dirt thin and low on the body.
- No real maker's badge or name. The proportions are the ones of a common American car of about 2022.

## Card C, ramp: `airstairs`, `crewvan`, `firetruck`, `lavatory`, `deicer`

- `airstairs`: passenger stairs on a light truck, 8.0 m long, 2.16 m wide. The cab of `truck_cab.py`, on the frame a closed flight of steps that
  leads up over the cab to a platform at 2.75 m with bumper and folding side rails. Steps with grating, handrails on both sides with panels below,
  hydraulic cylinder, stabilisers, lamps along the steps. White with a blue line. No roof.
- `crewvan`: high roof passenger van as crews and mechanics use it, 5.6 m long, 2.05 m wide, 2.5 m high, wheels 0.70 m. Sliding door on the right, windows all around, amber
  beacon on the roof, yellow reflecting stripe, `crew_name` on both sides. Smooth body as described above.
- `firetruck`: airport fire engine with three axles, 11.6 m long, 3.0 m wide, 3.7 m high, wheels 1.35 m with coarse tread. Lime yellow (the copy's
  paint), wide cab with a very large windscreen, water cannon on the front bumper and a second one on a folded boom along the roof, roller doors for
  equipment, blue and red light bars, white reflecting stripe, `fire_name`, `unit_fire`.
- `lavatory`: small service truck, 6.0 m long, 2.16 m wide, `truck_cab.py`, a steel tank in two chambers, a work platform with rails and steps at the
  rear, hose with the big coupling, blue fluid gauge, `lavatory_name`.
- `deicer`: truck 9.5 m long, 2.5 m wide, tank for 1,800 gallons with an insulated white body, heater with exhaust, and a folded boom on a turntable
  with an enclosed operator's cabin of glass resting above the cab. Total height about 4.2 m when folded. `deice_name`, `stand_clear`.

## Card D, road: `suv`, `saloon`, `pickup`, `van`, `shuttle`

- `suv`: 4.80 m long, 1.90 m wide without mirrors, 1.74 m high, wheelbase 2.76 m, wheels 0.73 m, roof rails. Start with it; there are 7,500 of them.
- `saloon`: 4.88 m, 1.84 m, 1.45 m high, wheelbase 2.82 m, wheels 0.67 m.
- `pickup`: crew cab, 5.85 m, 2.03 m, 1.95 m high, wheelbase 3.68 m, wheels 0.81 m, open bed with ribbed floor and tailgate, step boards.
- `van`: family van with sliding doors, 5.15 m, 2.00 m, 1.78 m high, wheelbase 3.06 m, wheels 0.70 m.
- `shuttle`: parking shuttle bus on a truck chassis, 9.2 m long, 2.5 m wide, 3.0 m high: cab front of a heavy van, box body with rounded edges and
  a long row of tinted windows, one wide glass door behind the front wheel on the right, seats and rails inside, air conditioner on the roof, luggage rack behind the door.
  Paint in the copy's colour below the windows, `shuttle_name` on both sides, `shuttle_sign` lit above the windscreen.

Take the models in the order of the card. A model that is not good yet is better left out than handed over: say which ones are finished.
