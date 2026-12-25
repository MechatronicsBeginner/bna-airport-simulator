# Job: 1,000 random days at the airport without a jam or a touch

Holder: nobody
Branch: job/random-days

## Goal

Section 5 of `docs/blueprint.md` asks for 1,000 random days in which no aircraft touches another and nobody gets stuck. Claude's cloud computer is too slow
for that, Peter's laptop is not. When this job is done, we know: either 1,000 good days, or a list of the days that went wrong.

This job finds faults. It does not repair them. The tower's code belongs to `living-airport`, which Claude is finishing.

## Right now

**On hold since December 25, 2026.** The new stands and routes (`5417479`) are in, but Claude tried 15 days on them and all 15 were bad: 0 squeezed, 480 touches
and 280 jumps. Aircraft that leave C22 jump 67 m, because one of its ways ends on the lane (node 225) and not at the stand (node 707). It has to be
repaired on `job/living-airport` first. Do step 1 if you like, because it only measures the laptop's speed. Do not start step 2 before this paragraph is gone.

Nothing has run on the laptop yet. The runner `tools/ops/many_days.gd` is written and was tried on 3 days (all good). It starts several programs without a window
and adds up their results. It can be stopped and started again: it goes on after the last finished batch of 5 days.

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

- Nothing yet.

## Decided, do not reopen

- A day is good with 0 squeezed, 0 touches and 0 jumps. Aircraft that turn back or go around are normal.
- Do not merge newer work into this branch during the run. Days from different states of `ops/`, `data/` and `core/` must not be added up.

## Needed from others

- Nothing yet.
