# Job: Version 5, the management core

Holder: claude
Branch: job/version-5

## Goal

Peter can run the airport as a manager: every flight is served from shared crews and vehicles, late flights say why, a game can be saved and loaded, and time can be skipped.
`docs/SPRINT_QUEUE.md` holds the tasks with their pass marks (sprints 1 to 3). At its Stop Gate 2 Peter plays and decides whether it is fun.

## Right now

Everything is built, the screens by Gemini are reviewed and in. Stop Gate 2: Peter plays `main` and answers whether running this airport is fun. On December 27 Peter saw
Southwest 4206 stand still near the runway for somebody a mile away (seed 1798394129). Repaired: whoever waits does so close to the others, arrivals keep a margin around
their plan until they have left the runway, and the flight list says who goes first. Any further fault that Peter reports is repaired here.
Skipped and watched days agree within 1 % with flights by tables. The comparison with the full physics was not repeated after this repair.

## Next steps

1. **Peter** plays. Until the answer, only faults that Peter reports are repaired here.
2. After a change in `ops/`: `tools/ops/measure_tower.gd` (2 minutes), then `tests/skip_days.gd` with `watched=tables` (3 minutes), at the end with the physics (40 minutes).
   After a change in `ui/`: `tests/run.gd -- --milestone screens` and `tests/play_screens.gd`.

## Done

- Sprint 0: both job branches are in `main`, the satellite is parked.
- Sprint 1: the tower's longest look takes about 3 ms instead of 25 (`ops/taxi_rails.gd`).
- Sprint 2, items 1 to 3: `ops/gate_jobs.gd`, `ops/aircraft_times.gd`, `ops/demand.gd`, `ops/log_book.gd`.
- Sprint 2, items 4 and 5: saves (`tests/test_saves.gd`), flights by tables, `ops/skip_ahead.gd`.
- Sprint 3, item 1: crews and tugs of the player's size, the reason for every delay.
- Sprint 3, item 2: the screens (Gemini), with the repairs of the review in 902d3cd.

## Decided, do not reopen

- No scenery, liveries, weather pictures or further aircraft types before Stop Gate 2.

## Needed from others

- Nothing.
