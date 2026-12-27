# Job: Version 5, the management core

Holder: claude
Branch: job/version-5

## Goal

Peter can run the airport as a manager: every flight is served from shared crews and vehicles, late flights say why, a game can be saved and loaded, and time can be skipped.
`docs/SPRINT_QUEUE.md` holds the tasks with their pass marks (sprints 1 to 3). At its Stop Gate 2 Peter plays and decides whether it is fun.

## Right now

Nothing is in work here. `ops/` is finished for Version 5 and waits for the screens (`job/gate-chart`). The proof of the 5 % stands in the queue under Sprint 2.

## Next steps

1. The screens are a job of their own, `job/gate-chart`, card in `docs/handoff/jobs/gate-chart.md`. They change only `ui/` and `tests/`.
2. **Claude** Merge and review the screens, then `main`, a fresh `job/random-days`, and Stop Gate 2.
3. After a change in `ops/`: `tools/ops/measure_tower.gd` (2 minutes), then `tests/skip_days.gd` with `watched=tables` (3 minutes), at the end with the physics (40 minutes).

## Done

- Sprint 0: both job branches are in `main`, the satellite is parked.
- Sprint 1: the tower's longest look takes about 3 ms instead of 25 (`ops/taxi_rails.gd`).
- Sprint 2, items 1 to 3: `ops/gate_jobs.gd`, `ops/aircraft_times.gd`, `ops/demand.gd`, `ops/log_book.gd`.
- Sprint 2, items 4 and 5: saves (`tests/test_saves.gd`), flights by tables, `ops/skip_ahead.gd`.
- Sprint 3, item 1: crews and tugs of the player's size, the reason for every delay.

## Decided, do not reopen

- No scenery, liveries, weather pictures or further aircraft types before Stop Gate 2.

## Needed from others

- Nothing.
