# Job: Version 5, the management core

Holder: claude
Branch: job/version-5

## Goal

Peter can run the airport as a manager: every flight is served from shared crews and vehicles, late flights say why, a game can be saved and loaded, and time can be skipped.
`docs/SPRINT_QUEUE.md` holds the tasks with their pass marks (sprints 1 to 3). At its Stop Gate 2 Peter plays and decides whether it is fun.

## Right now

Sprint 2, item 5: the last proof. 12 days with the full physics are compared with skipped ones (`tests/skip_days.gd`); together they must agree within 5 %.
Crews, tugs and the reasons for delays (Sprint 3, item 1) are built and tested: `ops/services.gd`, `tests/test_pools.gd`.

## Next steps

1. **Claude** Write the result of the 12 days below and in the queue. If the delay is more than 5 % off, measure `data/ops/tower_waits.tsv` against the physics.
2. The screens are a job of their own, `job/gate-chart`, card in `docs/handoff/jobs/gate-chart.md`. They change only `ui/` and `tests/`.
3. **Claude** Merge and review the screens, then `main`, a fresh `job/random-days`, and Stop Gate 2.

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
