# BNA Airport Simulator

A personal airport simulator for Windows, modelled on Nashville International (BNA). Built in Godot 4.8 with typed GDScript.
`docs/blueprint.md` is the design. Read its sections 1 to 3 and the sections your job card names, nothing else.

## Rules nobody breaks

1. `core`, `data`, `flight`, `ops` and `biz` run without graphics. `tests/test_modules.gd` lists what each folder may use.
2. Every player action is a `Command`. Screens never change the simulation directly.
3. Same save, same commands, same result. Random numbers come from `sim.random.stream(name)`, never from `randf()`.
4. Numbers live in tables under `data/`, with the unit in the column header. No magic numbers in code.
5. Inside the code everything is metres, seconds, kilograms, newtons and radians. Feet, knots and dollars appear only on screen.
6. Simulation state uses plain `float` (64-bit). `Vector3` is 32-bit, so it is for drawing only.
7. World axes: x east, y up, z south, in metres from the airport reference point. Tables store east and north, so z = -north.
8. Do not change a class that other folders use, and do not add a dependency, unless your job card says so. Report the need instead.

## Style

- Every variable, parameter and return value has a type. The project treats a missing one as an error.
- Comments say why, not what. Each class starts with a short `##` description.
- Tabs for indentation. Lines under 140 characters.
- Commit the `.uid` files that Godot creates.

## Commands

`G` is the Godot binary (`/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64` in the cloud workspace).

```
$G --headless --path . --import                                  # after adding files or class names
$G --headless --path . --script res://tests/run.gd               # quick tests, all
$G --headless --path . --script res://tests/run.gd -- flight     # only files with "flight" in the name
tools/test_side_by_side.sh                                       # quick tests, one program per file, much faster
tools/render.sh res://path/to/scene.tscn out.png                 # picture without a screen (slow, software drawing)
```

## Finishing a job

Work only on your own branch and only in the files your card allows. Commit in small steps with a clear first line.
Report: what changed, the last lines of the test output, and anything you were unsure about. Say so plainly if something does not work.
