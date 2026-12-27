# Job: Version 5, the management core

Holder: claude
Branch: job/version-5

## Goal

Peter can run the airport as a manager: every flight is served from shared crews and vehicles, late flights say why, a game can be saved and loaded, and time can be skipped.
`docs/SPRINT_QUEUE.md` holds the tasks with their pass marks (sprints 1 to 3). At its Stop Gate 2 Peter plays and decides whether it is fun.

## Right now

Sprint 2, item 5: skipping works and is tested. Still to prove: 12 days with the full physics agree with skipped ones within 5 % (`tests/skip_days.gd`).
Against the tower with flights by tables they do.

## Next steps

1. **Claude** Sprint 2, in the order of the queue.
2. Sprint 3: `ops/` by Claude, the screens in `ui/` as a job of their own.

## Done

- Sprint 0: both job branches are in `main`, the satellite is parked.
- Sprint 1: the tower's longest look takes about 3 ms instead of 25 (`ops/taxi_rails.gd`).
- Sprint 2, items 1 to 3: `ops/gate_jobs.gd`, `ops/aircraft_times.gd`, `ops/demand.gd`, `ops/log_book.gd`.

## Decided, do not reopen

- No scenery, liveries, weather pictures or further aircraft types before Stop Gate 2.

## Needed from others

- Nothing.
