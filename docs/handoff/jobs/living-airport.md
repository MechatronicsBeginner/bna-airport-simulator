# Job: the living airport (version 4)

Holder: claude
Branch: job/living-airport

## Goal

Version 4 of the game: aircraft of four airlines land, taxi to their gate, are served, get pushed back, taxi out and take off, for hours, without jams
and without anybody driving through anybody. Peter plays it and decides about milestone 3 (business). `docs/blueprint.md` sections 5 to 7 and 13.

## Right now

Everything at a gate follows the flight now: `ops/turnaround.gd` turns a visit into a `GateWork` (`data/gate_work.gd`) from the timetable
`data/ops/gate_jobs.tsv`, and `ui/stage.gd` hands it to the views in every picture through `AirportView.show_work`. Jet bridges, doors, hoses, chocks, cones, loaders,
bag trains, fuel and catering trucks, the push tug and the crews all move by it. Pictures of them have been looked at.

Vehicles that drive rounds on the ramp wait for aircraft (`world/vehicles/give_way.gd`). `ui/stage.gd` tells them the way of every aircraft with its times. The tower
gives 15 s notice before a push (`push_notice` in `data/ops/rules.tsv`), so that they can clear the road behind it.

The drawing is being made lighter, because the airport is much fuller now. `tools/hangar/far.gd` (begun, not in use yet) will join all parts of an aircraft into
one simple shape for aircraft that stand far away. Nothing else is half done at this commit.

## Next steps

1. **Claude** One simple shape for distant aircraft: each one is drawn in about 190 orders now, two thirds of all orders in the chase view. Those that taxi or
   stand further than about 600 m away get a joined shape and share their materials.
2. Random days on the present network, towards 1,000 (`tests/ops_days.gd`, two programs side by side, about 80 s a day). Any change in `ops/` or its tables
   means starting again.
3. All quick tests side by side, motion test, then **Claude** builds version 4 (`project.godot` to 0.4.0).
4. **Claude**, only if cheap: gates where a vehicle finds no way: B7 and C17 front loader, C14 bag train, C24 and D3 rear loader and bag train, C15 push tug.

## Done

- Taxi network, ways, reservations, tower, gates, airlines (`ops/`), tested on 139 random days with turning wind without a fault (before the push at B3 became shorter).
- Flight module hands aircraft over at the runway exit and takes them back at the lined-up place.
- Crews choose takeoff power and mass for the runway (`flight/takeoff_plan.gd`), brake late for a far exit, keep a windy approach.
- Game screen: every aircraft drawn from its plan, flight list, weather panel, camera on any aircraft, lamps and sounds.
- An hour with real physics: 19 landings, 13 takeoffs, no go-around, nobody touched anybody.
- Turnaround at 24 gates: vehicles, tug, bridge, doors, hoses and crews (see "Right now").
- Whole turnarounds: 80 minutes with flights at all 24 gates, every vehicle is in time and home before the push, and no vehicle, bridge or aircraft
  touches another one (`tests/test_gates.gd`, one minute).
- Liveries for Southwest, American, United, SkyTeam and New Mexico One (`tools/hangar/liveries.py`), looked at from all sides on the model.
- Pictures of the running game with four airlines at their gates, looked at.
- Every airline gets its share of the flights in turn (`_owed` in `ops/ops_module.gd`), and an aircraft with special colours is there only once.
- The flight list fits its room from the first picture on. A quick test of the whole airport with real flights (`tests/test_airport_life.gd`, 12 s).
- No blades of grass are planted where none grows (`assets/ground/grass.png` from `tools/ground/build_grass.py`; run it again after a change of
  `ground.png` or `road_map.png`). People who stand still rest until their next move.
- Ramp traffic waits for aircraft: no touch in 150 minutes with flights, nobody more than 3 minutes late (`tests/test_give_way.gd`).

## Decided, do not reopen

- Everything at a gate follows from the visit and the time alone. Nothing is saved, so pause, replay and saves need nothing extra. Crews and vehicles from
  pools, delays and the gate chart come in version 5.
- Service vehicles wait beside their own stand, outside the red line, as they do at a real gate. They do not come over the ramp roads yet.
- D6 has no room for a bridge and takes no flights. C4, C5, C7, C10, T2 and T5 could take flights, but no airline of the list has them yet.
- The present 737 stays as it is. Peter builds a better one.
- All flights are 737-800s for now.

## Needed from others

- Nothing.
