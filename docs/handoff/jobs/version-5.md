# Job: Version 5, the management core

Holder: claude
Branch: job/version-5

## Goal

Peter can run the airport as a manager: every flight is served from shared crews and vehicles, late flights say why, a game can be saved and loaded, and time can be skipped.
`docs/SPRINT_QUEUE.md` holds the tasks with their pass marks (sprints 1 to 3). At its Stop Gate 2 Peter plays and decides whether it is fun.

## Right now

Sprint 1: `ops.look` sometimes takes more than 20 ms. The cause is in `docs/handoff/jobs/random-days.md`: whole paths are worked out anew when an aircraft moves up in the
line at the runway.

## Next steps

1. **Claude** Sprint 1: `ops/taxi_path.gd`, `ops/taxi_planner.gd`, `ops/ops_module.gd`. Shown by `tests/ops_days.gd -- days=1 seed=20017 step=0.15`.
2. **Claude** Sprint 2, in the order of the queue.
3. Sprint 3: `ops/` by Claude, the screens in `ui/` as a job of their own.

## Done

- Sprint 0: both job branches are in `main`, the satellite is parked.

## Decided, do not reopen

- No scenery, liveries, weather pictures or further aircraft types before Stop Gate 2.

## Needed from others

- Nothing.
