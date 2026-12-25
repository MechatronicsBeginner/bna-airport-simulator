# Job: windsocks that Peter can find and that move like cloth

Holder: nobody
Branch: job/windsocks

This is a trial job: small on purpose, to try out the handover. Do not make it bigger.

## Goal

Peter asked for several windsocks around the airport. Nine are in the game already, at their real places, but Peter did not notice them. When this job is
done, they know where to look, the socks move believably, and a test proves that they point the right way.

## Right now

Nothing is begun. Everything compiles and all tests pass.

## Next steps

1. Look first: run the game with `G --path .` and find the windsocks. Places are the rows `windcone` in `assets/airfield/aids.tsv` (metres east and north).
   Write under "Done" which of them can be seen well from the tower and the chase camera, and from about how far away. Change nothing yet.
2. `tests/test_wind_cones.gd`, new, in the style of `tests/test_cameras.gd`: there are nine; each stands on the ground; for wind from north, east,
   south and west the tail points downwind. If the test finds a fault in `world/airfield/wind_cone_view.gd`, repair it.
3. The sock swings a little from side to side around the wind's direction, slowly in light wind, faster and less far in strong wind. Do it in
   `world/airfield/wind_cone.gdshader`, next to the flutter that is there. Each number is a `uniform` with its unit in a comment.
4. Peter looks at one windsock in calm and in strong wind and says if it looks right.

## Files for this job

Only `world/airfield/wind_cone_view.gd`, `world/airfield/wind_cone.gdshader`, `tests/test_wind_cones.gd` with its `.uid`, and this file. Claude is working
on version 4 at the same time, in other files. Nothing here may touch `ui/`, `view/`, `ops/` or `flight/`.

## Done

- Nothing yet.

## Decided, do not reopen

- The nine places come from the FAA chart and a laser scan. Do not move, add or enlarge windsocks: `aids.tsv` is made by a tool.
- A wind of 15 knots holds the sock straight out.

## Needed from others

- If they are too hard to find at their real size, write here what would help. Peter decides.
