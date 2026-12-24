# Job: the living airport (version 4)

Holder: claude
Branch: job/living-airport

## Goal

Version 4 of the game: aircraft of four airlines land, taxi to their gate, are served, get pushed back, taxi out and take off, for hours, without jams
and without anybody driving through anybody. Peter plays it and decides about milestone 3 (business). `docs/blueprint.md` sections 5 to 7 and 13.

## Right now

Gates that follow the flights. The timetable (`data/ops/gate_jobs.tsv`, `ops/turnaround.gd`) turns a visit into a `GateWork` (`data/gate_work.gd`): when each job at
the gate begins and ends. `ui/stage.gd` hands it to the views in every picture through `AirportView.show_work`. The jet bridges use it already
(`world/buildings/jet_bridge_view.gd`), but no picture of a moving bridge has been looked at yet.

The ways of the vehicles are laid out: `tools/vehicles/flight_gates.py` writes `assets/vehicles/service.json` (loaders, bag train, fuel or catering truck, push tug, and
the chocks, cones and cable that people put down). `world/vehicles/gate_service.gd` says where each of them is at any moment. **Nothing draws them yet**: the view
`world/vehicles/gate_view.gd` comes next. Doors, hoses and crews around the aircraft still do not follow the flights.

## Next steps

1. A view that drives them by the timetable (`world/vehicles/gate_view.gd`), with the tug that pushes the aircraft back and drives home again.
2. Doors of the holds and the galley open and close by the timetable (`AircraftView.open_doors` can only open them once so far).
3. Hoses, cable, chocks and cones only during their job, crews only while they work (`world/people/crew_view.gd`; **Claude** for `tools/people/place_people.py`).
4. **Claude** Gates where a vehicle finds no way: B7 and C17 front loader, C14 bag train, C24 and D3 rear loader and bag train, C15 push tug.
5. **Claude** Liveries for Southwest, American, United, SkyTeam and New Mexico One: `docs/jobs/11-liveries.md`.
6. Moving ramp traffic (`world/vehicles/ramp_traffic_view.gd`) stops for aircraft that cross its road.
7. First picture of the game: the flight list is taller than its room for a moment (`ui/game.gd`, `_arrange`).
8. A quick test of the tower with real flights. All quick tests side by side, motion test, then **Claude** builds version 4 (`project.godot` to 0.4.0).

## Done

- Taxi network, ways, reservations, tower, gates, airlines (`ops/`), tested on 139 random days with turning wind without a fault (before the push at B3 became shorter).
- Flight module hands aircraft over at the runway exit and takes them back at the lined-up place.
- Crews choose takeoff power and mass for the runway (`flight/takeoff_plan.gd`), brake late for a far exit, keep a windy approach.
- Game screen: every aircraft drawn from its plan, flight list, weather panel, camera on any aircraft, lamps and sounds.
- An hour with real physics: 19 landings, 13 takeoffs, no go-around, nobody touched anybody.

## Decided, do not reopen

- Everything at a gate follows from the visit and the time alone. Nothing is saved, so pause, replay and saves need nothing extra. Crews and vehicles from
  pools, delays and the gate chart come in version 5.
- Service vehicles wait beside their own stand, outside the red line, as they do at a real gate. They do not come over the ramp roads yet.
- D6 has no room for a bridge and takes no flights. C4, C5, C7, C10, T2 and T5 could take flights, but no airline of the list has them yet.
- The present 737 stays as it is. Peter builds a better one.
- All flights are 737-800s for now.

## Needed from others

- Nothing.
