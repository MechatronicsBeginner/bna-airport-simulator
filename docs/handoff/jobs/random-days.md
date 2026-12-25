# Job: 1,000 random days at the airport without a jam or a touch

Holder: gemini
Branch: job/random-days

## Goal

Section 5 of `docs/blueprint.md` asks for 1,000 random days in which no aircraft touches another and nobody gets stuck. Claude's cloud computer is too slow
for that, Peter's laptop is not. When this job is done, we know: either 1,000 good days, or a list of the days that went wrong.

This job finds faults. It does not repair them. The tower's code belongs to `living-airport`, which Claude is finishing.

## Right now

The 40-day trial finished on the network of `21c75fb` (results in `build/days/9c8bdde-b374ebc-b03ca5a/`): all 40 days were good, 0 bad,
0 without a result, in 5m34s (~2h19m projected for 1,000 days).

Follow-up single-process checks on `seed=20017` (`side=1`) found 0 bad days, but exposed a >20 ms simulation frame spike inside
`sim.run_until()` (45.1 ms at `step=2.0`, 22.5 ms at `step=0.15`), exceeding the 4 ms simulation budget and the 18.18 ms 55 FPS frame
budget. The spike has been diagnosed via temporary `Time.get_ticks_usec()` instrumentation (since reverted; `ops/` unchanged).

Peter deferred the full 1,000-day run until this spike is addressed and Version 5 `ops/` changes land.

## Next steps

1. Trial, a few minutes: `G --headless --path . --script res://tools/ops/many_days.gd -- days=40 seed=20001 side=8`. Note how long it took and work out how
   long 1,000 days will take. If that is more than 3 hours, tell Peter and wait for their answer.
2. The real run: the same command with `days=1000 seed=10001 side=8`. It prints a line every minute. Wait in one long command, or look at most every
   15 minutes: watching costs quota and changes nothing.
3. Write the last line it prints under "Done", word for word, with the name of the folder in `build/days/`, which stands for the exact state of the code.
4. Only if there are lines that begin with `BAD`: write each one down. Run the first three of them alone (`tests/ops_days.gd -- days=1 seed=NUMBER`). The same
   number gives the same day, so the fault must come again. Write down the lines it prints below the day: who touched whom, when and where.
   Read `ops/` to explain the cause if you can, and mark it as a guess. Change nothing in `ops/`.
5. Commit, push, `give`.

If the run was stopped, some Godot programs may still be working in the background. Wait until they have ended (at most a few minutes) before you start it again.

## Files for this job

Only this file, and `tools/ops/many_days.gd` if the runner itself has a fault on Windows. The results in `build/` stay on the laptop: git ignores them.

## Done

- 40-day trial (`days=40 seed=20001 side=8`, `build/days/9c8bdde-b374ebc-b03ca5a/`): 40 good days, 0 bad, 0 without a result,
  20,925 landings, 5m34s wall time (~2h19m projected for 1,000 days).
- Single-process checks on `seed=20017` (`side=1`): 0 bad days.
  - `step=2.0`: 35-49 s/day, slowest step 39.3-45.1 ms.
  - `step=0.15`: slowest step 22.5 ms uninstrumented, purely inside `sim.run_until()`.
- Diagnosis of the >20 ms spike on `days=1 seed=20017 step=0.15` (temporary `Time.get_ticks_usec()` instrumentation in `ops/` and
  `tests/ops_days.gd`, fully reverted; no `ops/` code changed):
  - **Worst step:** `sim.now=58545000` (`ops.look` inside step `[58544850..58545000]`).
    - First pass (`ops_module.gd`): `sim.run_until()` 24.269 ms, `OpsModule.handle()` / `_look()` 24.241 ms.
      - `OpsModule._move_line()`: 20.381 ms (1 call) — `_longer()` 14.614 ms (4), `GroundTrip.along()` 3.529 ms (4),
        `routes()` 0.071 ms (4).
      - `OpsModule._try_approach()`: 3.826 ms (2 calls) — `TaxiPath.going()` miss 2.465 ms (1), `TaxiPlanner.find()` 1.156 ms (2).
    - Second pass (with `TaxiPath` inner timers, `hours=19.1`): `sim.run_until()` 21.882 ms, `_look()` 21.867 ms.
      - `OpsModule._move_line()`: 18.421 ms (1 call) on runway `2L`, calling `_lead_on()` 4 times:
        - `OpsModule._longer()` -> `TaxiPath.longer()` -> `TaxiPath.leaving()` (4 cache misses): 13.429 ms
          (`Southwest 2369` 40+1 steps / 1,596 samples / 3,190 m; `Southwest 3710` 60+2 / 1,645 / 3,287 m;
          `Delta 1939` 41+1 / 1,450 / 2,897 m; `Southwest 1239` 39+1 / 1,251 / 2,500 m).
        - `GroundTrip.along()` (4): 3.003 ms; `OpsModule._go()` / `GroundPlan.take()` (4): 1.230 ms;
          `GroundPlan.clashes()` (4): 0.635 ms; `TaxiNet.routes()` (4): 0.046 ms.
      - `OpsModule._try_approach()` (2): 3.419 ms — `TaxiPath.going()` miss 2.390 ms (1), hit 0.001 ms (1),
        `TaxiPlanner.find()` 0.861 ms (2), `ways_in()` 0.013 ms (2).
      - All 5 `TaxiPath` builds combined (6,937 samples, 407 own blocks):
        `_add_taxi()` 14.143 ms (of which `_rail()` 7.340 ms, sample/speed loop ~6.803 ms),
        `_find_blocks()` 0.688 ms, `_add_push()` 0.409 ms, `_find_holds()` 0.278 ms, `_find_runway()` 0.061 ms.
  - **Other >20 ms `ops.look` spikes observed on `seed=20017` (`step=0.15`):**
    - `sim.now=68337500` (pass 1): 21.668 ms — `_move_line()` 21.527 ms (`_longer()` 14.035 ms (4), `GroundTrip.along()` 4.298 ms (4)).
    - `sim.now=31853500` (pass 2): 21.046 ms — `_try_approach()` 20.883 ms (`TaxiPath.going()` 2 misses 14.898 ms,
      `TaxiPlanner.find()` 5.841 ms (2)).
  - **Diagnosis (root cause, `ops/` unchanged):**
    1. `TaxiPath.longer()` rebuilds the entire path from scratch via `TaxiPath.leaving()` / `going()` (full `_rail()` resampling,
       two smoothing passes, heading integration, and `_add_taxi()` `_speed_on()` loop over 1,250-1,650 samples at 2.0 m / `FINE=2`),
       costing ~3.4-3.7 ms per cache miss (vs ~0.02 ms on a cache hit in the 600-entry FIFO `_paths` cache).
    2. `OpsModule._move_line()` is not capped by `TRIES_A_LOOK = 2`, so a runway queue shift (`2L`) triggers 4 uncached
       `_lead_on()` -> `_longer()` -> `GroundTrip.along()` -> `clashes()` -> `take()` updates in one `ops.look`, on top of up to
       2 `_try_approach()` / `_try_departure()` calls.
    3. Even inside `TRIES_A_LOOK = 2`, 2 cold `TaxiPath` misses in `_try_approach()` / `_try_departure()` can reach ~21 ms.
       At `step=2.0`, up to 4 `ops.look` events (`LOOK_EVERY = 500` ms) run inside one `sim.run_until()`, explaining the 39.3-45.1 ms peak.

## Decided, do not reopen

- A day is good with 0 squeezed, 0 touches and 0 jumps. Aircraft that turn back or go around are normal.
- Do not merge newer work into this branch during the run. Days from different states of `ops/`, `data/` and `core/` must not be added up.

## Needed from others

- Peter deferred the full 1,000-day run until the >20 ms `ops.look` spike (`OpsModule._move_line()` / `TaxiPath.longer()` ->
  `TaxiPath.leaving()` / `_add_taxi()` / `_rail()`, plus cold `TaxiPath` cache misses) is addressed and Version 5 `ops/` changes land.
