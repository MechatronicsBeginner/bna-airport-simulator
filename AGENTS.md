# BNA Airport Simulator

A personal airport simulator for Windows, modelled on Nashville International (BNA). Built in Godot 4.8 with typed GDScript.
These rules hold for every AI that works here: Claude, Gemini, Copilot or another. `docs/blueprint.md` is the design. Read its sections 1 to 3
and the sections your job names, nothing else.

## First thing in every session, and after every pause

1. Run `G --headless --path . --script res://tools/handoff/handoff.gd -- start`. It says who holds which job and what to do next.
2. Read the job file it names in `docs/handoff/jobs/`, then the parts of `docs/handoff/knowledge.md` that the job touches.
3. If you take over a job from another AI, read `docs/handoff/README.md` first. It is short.

## One job, one AI at a time

- Work only on your own branch: Claude `job/<job>`, Gemini `gemini/<job>`, Copilot `copilot/<job>`. Never commit to another AI's branch.
- Never force-push, never `git reset --hard` or `git clean` over work you did not make, and never merge into `main` unless Peter asks for it.
- What is not pushed does not exist. Commit and push after every finished step and at least every 20 minutes, with the job file brought up to
  date in the same commit. Unfinished work goes out too, as `WIP: ... [skip ci]`.

## Rules nobody breaks

1. `core`, `data`, `flight`, `ops` and `biz` run without graphics. `tests/test_modules.gd` lists what each folder may use.
2. Every player action is a `Command`. Screens never change the simulation directly.
3. Same save, same commands, same result. Random numbers come from `sim.random.stream(name)`, never from `randf()`.
4. Numbers live in tables under `data/`, with the unit in the column header. No magic numbers in code.
5. Inside the code everything is metres, seconds, kilograms, newtons and radians. Feet, knots and dollars appear only on screen.
6. Simulation state uses plain `float` (64-bit). `Vector3` is 32-bit, so it is for drawing only.
7. World axes: x east, y up, z south, in metres from the airport reference point. Tables store east and north, so z = -north.
8. Do not change a class that other folders use, and do not add a dependency, unless your job says so. Report the need instead.
9. The physics are our own, in `flight/`. Never use Godot's physics for anything that flies, rolls or taxis: no `RigidBody3D`,
   `CharacterBody3D`, `VehicleBody3D`, `move_and_slide`, `_physics_process`, and no Jolt or physics settings.

## The engine

- Only Godot **4.8-stable**, the standard version without .NET. Another version rewrites files that all of us share.
- Do not work with the Godot editor open. It saves `project.godot`, scenes and `.import` files by itself. Run the game instead.
- `.godot/` is a private cache of each computer and never goes to GitHub. After every pull, merge, new file or new `class_name`, run `--import`
  before you believe an error. "Could not find type" and "Identifier not declared" usually mean an old cache, not a fault in the code.
- Commit the `.uid` and `.import` files that Godot makes, together with their file. Move and delete them together with it. Never write one by hand.
- Files that a tool made are never edited by hand. `tools/handoff/zones.tsv` lists them, and who may change what.

## Style

- Every variable, parameter and return value has a type. The project treats a missing one as an error.
- Comments say why, not what. Each class starts with a short `##` description.
- Tabs for indentation. Lines under 140 characters.

## Commands

`G` is the Godot binary. On Peter's laptop: `C:\BNA\godot\Godot_v4.8-stable_win64_console.exe`. In Claude's cloud workspace:
`/tmp/godot_bin/Godot_v4.8-stable_linux.x86_64`.

```
G --headless --path . --import                                              after adding files or class names
G --headless --path . --script res://tests/run.gd                           quick tests, all
G --headless --path . --script res://tests/run.gd -- flight                 only files with "flight" in the name
G --headless --path . --script res://tools/handoff/handoff.gd -- check      everything that must hold before a handover
G --path .                                                                  play (on the laptop)
tools/test_side_by_side.sh                                                  quick tests, much faster (needs bash)
tools/render.sh 1600x1000 res://path/to/scene.tscn out=FILE.jpg             picture without a screen (cloud only, slow)
```

A test passes when its last line says `0 failed`. Lines about leaked instances or resources at the end are normal.

## Finishing

Report what changed, the last lines of the test output, and anything you were unsure about. Say so plainly if something does not work.
Never weaken, skip or delete a test to make it pass.
