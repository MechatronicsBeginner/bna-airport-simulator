# Job: Gate chart, crews, saves and skip buttons (Version 5 screens)

Holder: gemini
Branch: job/gate-chart

## Goal

Peter runs the airport from four screens and can answer "why was that flight late, and what do I do about it?" without leaving the game. Pass mark: a
scripted test presses the real buttons through a full day, sizes a crew, saves, loads and skips, without an error or a warning.
Only `ui/` and `tests/`. The simulation is finished: `ops/`, `core/`, `flight/` and `data/` stay as they are. No scenery, aircraft or weather work.

## Right now

All 5 steps are done and committed:
1. Gate chart (`ui/panels/gate_chart.gd`), `G` shortcut, numeric gate sorting, `FlightList` row height set to `UiStyle.BUTTON_HEIGHT`.
2. Crews panel (`ui/panels/crew_panel.gd`) with pool sizing, busy counts, average delay, and causes worst-first (no prices).
3. Skip menu in `ui/panels/time_bar.gd`, opaque progress overlay `ui/panels/skip_overlay.gd` (no cancel button), `PlayClock.restart()`, `Stage.clear()`, and unified `_restart_view()` reset in `ui/game.gd`; replay closes the screens and disables skip/save/load.
4. Saves panel (`ui/panels/save_panel.gd`) with overwrite/load confirmation, daily 05:00 autosave with `SaveFile.prune()` on `user://autosaves/` only, and `WeatherPanel.show_weather()` (plus `WeatherPanel.choose()` clearing previous buttons in `ButtonGroup`).
5. Scripted test `tests/milestone_screens.gd` covering a 06:00–06:00 day at 100% and 125% scaling, all button minimum sizes >= 44 px and `FOCUS_NONE`, and edge cases.

Everything below exists in `ops/` and `core/` and is tested there (`tests/test_pools.gd`, `test_skip.gd`, `test_saves.gd` show how it is used).

## Next steps, one commit each

1. **Gate chart**, `ui/panels/gate_chart.gd`, opened by a button "Gates" and the key G. One row for each of the 27 gates in `ops.airlines[i].gates`, sorted by name
   with numbers as numbers (B2 before B10). Time runs to the right: from 30 minutes ago to 90 minutes ahead, with a line at now.
   - Parked: `stage.works(clock.after, moment)[gate].chains` gives each of passengers, bags, fuel, catering and push as `Vector2(begin, end)` in seconds of game time.
     Draw the five as thin bars. The one named in `visit.critical` decides when it leaves: give it `UiStyle.ACCENT`. A mark at `due_out`, the plan, and at `ready_at`.
   - Expected and arriving visits (`Visit.gate`, `due_in`, `due_out`, milliseconds): one pale bar.
   - A tap on a row opens its details at the lower edge: flight, planned and expected time, and one sentence with the reason from
     `ops.services.cause(visit, maxi(visit.ready_at, sim.now), ops.times[visit.type_id].gate_time_least)`. It returns "" (on time), a chain,
     "late arrival" or "taxiways". A second tap, or a button, follows the aircraft with `Game.follow()`.
   - Redraw twice a second with `_draw()` on one Control, not with hundreds of nodes. The whole chart takes less than 1 ms a picture on the laptop.
2. **Crews**, `ui/panels/crew_panel.gd`: for each of `ops.services.pools` the name, "9 of 12 at work" from `services.busy(pool, ops.visits, sim.now)`, and − and + buttons.
   They send `sim.submit(OpsModule.SIZE_POOL, {"pool": pool, "size": size})`. It returns "" or a sentence to show. Limits: 1 to `Pool.most`. Below that: the day so far from
   `ops.book`: `average_delay()`, and the causes in `book.causes` (cause to [flights, seconds]), the worst first. Money comes in a later version: show no prices.
3. **Skip menu** in the time bar: Next landing, Next morning, Next problem, Skip season. `SkipAhead.new(sim, ops, SkipAhead.Goal.X)`, then `skip.work(30)` in
   every picture until it returns true, with a progress bar from `skip.share()`. "Next landing" today only moves the camera: that stays, as "Follow next".
   - Until `is_over()` draw no snapshot, take no commands and do not run the clock. The world must stay hidden behind the bar. There is no cancel button.
   - Afterwards everything that remembers the old moment has to begin anew, as after loading. Do that in one function: `PlayClock` (needs a `restart()`), `FlightRecorder`,
     replay, `Stage` (its `_works` know visits only by number and `changes`), puffs, sounds, notes, the followed aircraft.
   - `skip.found` is false when no problem came up in 91 days: say "No problems this season". For a problem, open the chart at `ops.problems[-1]`
     (keys time, number, callsign, gate, cause).
4. **Saves**, `ui/panels/save_panel.gd`: `SaveFile.write(path, sim.save_state())` returns an `Error`, `SaveFile.read(path)` returns {} for a damaged or newer file, then
   `sim.load_state(state)`. Files `user://saves/<name>.bnasave`. The list shows day, time and date, newest first. An autosave at 05:00 every game day goes to
   `user://autosaves/` and only there `SaveFile.prune()` runs: it deletes all but the newest five by name, so begin the names with a number that grows.
   Overwriting and loading ask once. After loading, the weather panel shows the weather of the loaded game.
5. **The scripted test**, `tests/milestone_screens.gd`: builds the panels without the 3D world, presses the real `Button`s (`pressed.emit()`), and runs a day from 06:00 to 06:00.
   Then the pass mark above, at 100% and 125% scaling, also checking that every visible button is at least 44 pixels high and wide at 125%.

## Edge cases that must look right

- Calm and empty: at 02:00 hardly anybody moves, a gate may be empty for hours ("Free"), no flight has left yet (no average instead of 0/0), no delays ("Everybody left on time"),
  no saves ("No saved games yet").
- Overnight aircraft: `due_out` lies up to ten hours ahead. Bars are cut at the edge of the chart, and their bags and push come far later than the rest.
- Crowded: all 27 gates taken at 125% scaling on 1920x1080. If it does not fit, it scrolls with two fingers, and the times stay on top.
- A pool of 1: flights hours late, bars far beyond the edge. After sizing up, the plan of everybody who waits changes at once.
- Pushing back: the visit is still at the gate in `works()` for some minutes, and a new one may already be expected there. Two visits in one row are normal.
- Two fingers over a panel scroll the panel, not the camera. Space, N, L, H, M, T and R keep working: buttons never take the keyboard (`UiStyle.button`).
- During a replay the four screens are closed, and skipping, saving and loading are disabled.

## Decided, do not reopen

- Trackpad only: every target at least 44 pixels high at 125% (`UiStyle.BUTTON_HEIGHT`), also the rows of the chart. The older flight list has 30 and gets the same here.
  Nothing needs a hover, a right click, a double click or a drag.
- Colour never carries the meaning alone. The worst chain also has its name in words.
- Look and words as in the other panels (`UiStyle`, `FlightWords`). Times on screen as hours and minutes, never as seconds or milliseconds.
- Screens read `ops` and snapshots, and change things only through `sim.submit()`, `SkipAhead` and `load_state()`.

## Needed from others

- Nothing yet. If a number is missing in `ops/`, write it here and go on with the next step.
