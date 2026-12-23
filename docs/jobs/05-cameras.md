# Job 5: cameras and trackpad gestures

For: Sonnet. Branch: `job/cameras`. Read first: `CLAUDE.md`, `tools/look/field.gd`, `view/aircraft/aircraft_view.gd`, `world/terrain/terrain_view.gd`, one file in `tests/`. You do not need the blueprint.

## Goal

The player has a laptop trackpad and no mouse. Every camera must be reachable and pleasant with two fingers, one finger and the keyboard. Nothing may need a right drag, a middle button, hovering or a tiny target. Movement feels like a good film camera: it answers at once, glides, and comes to rest within 0.3 s.

## You may change

New: `view/cameras/*`, `ui/input/*`, `ui/camera_bar/*`, `tests/test_cameras.gd`, `tools/ground/build_roofs.py`, `assets/buildings/roofs.png`, `tools/look/cameras.gd` and `.tscn`. Nothing else. `view` may use `core`, `data` and `world`; `ui` may use everything.

## What the trackpad sends (measured on the owner's laptop, Windows)

- Two fingers: wheel up, down, left and right button events, about 165 a second, each with a `factor` between 0.017 and 4. Both directions can come at once. Steps after lifting the fingers continue for a moment (Windows adds inertia), so do not add your own.
- Pinch: wheel up and down with Ctrl held, whole steps of 1.0 every 30 to 40 ms. It must be smoothed until it feels as even as two fingers.
- One finger: left button and motion. Tap: a click.

## Controls

| Wish | Trackpad | Keys |
|---|---|---|
| zoom | two fingers up and down, or pinch | + and - |
| turn around what you look at | two fingers left and right | Q and E |
| look around an aircraft | click and drag | arrow keys |
| move across the airport (free camera) | click and drag moves the ground under the finger | W A S D |
| select an aircraft | click, target at least 44 pixels wide | Tab for the next |
| change camera | on-screen buttons | 1 to 6 |

Pause (Space) and jump (N) belong to another job; leave those keys alone.

## The cameras, most important first

1. Chase: behind and a little above the aircraft, follows its heading with a soft lag, does not roll with it. Starts 55 m behind, 12 m above for a 40 m long aircraft; scale with length.
2. Orbit: circles the aircraft with angles fixed to the world.
3. Gear: rides with the aircraft close to a main wheel, sees both the tyre and the runway rushing by. Two fingers change the distance between 3 and 20 m; dragging moves around the wheel. Never inside the fuselage or below 0.3 m over the ground.
4. Runway edge: a person standing 60 m beside the touchdown point, 1.8 m above the grass, turning to follow the aircraft. The lens keeps the aircraft at about 40 percent of the picture's width; two fingers change that share. Left and right moves along the runway.
5. Tower: eyes in the control cab, turns by hand or follows the selected aircraft, lens 60 to 4 degrees.
6. Free: over the airport, zoom towards the pointer, moves faster when higher. Lowest 2 m, highest 4,000 m above the ground.

## Make

- `view/cameras/camera_wishes.gd` (`CameraWishes`): plain values for one frame: zoom, turn, look, move, pointer. No knowledge of devices.
- `ui/input/gestures.gd` (`Gestures`): `feed(event) -> bool` takes engine events, `step(delta) -> CameraWishes` gives the smoothed wishes. All speeds and curves are constants at the top with their units.
- `view/cameras/camera_rig.gd` (`CameraRig extends Camera3D`): `_init(ground: Callable, roof: Callable)` with east and north in, height in metres out; `choose(view: StringName)`; `follow(target: Node3D, length: float)`; `set_touchdown(place: Vector3, heading: float)`; `set_tower(place: Vector3)`; `advance(delta: float, wishes: CameraWishes)`. One small file for each camera, all with the same two or three functions, so that a seventh can be added without touching the others. Changing the camera glides for 0.35 s when both places are closer than 400 m, otherwise cuts. The target moves up to 80 m/s and must not shake: read its transform once a frame, after it has been moved.
- Speeds must not depend on the frame rate: use `1 - exp(-delta / time)` easing.
- Never through the ground, a building or the aircraft: `tools/ground/build_roofs.py REPOSITORY` draws `data/airport/buildings.json` into `assets/buildings/roofs.png`, 2 m a pixel over the square from east -3040, north 2740, 6080 m wide, 0.5 m a step above the ground. The rig keeps 1.5 m of room.
- `ui/camera_bar/camera_bar.gd` (`CameraBar`): six buttons at the bottom of the screen, at least 44 pixels high and 64 wide, each with a simple drawn icon (lines, drawn in code), its name and its key. The chosen one is marked. Panel colour #10151C at 72 percent, corners 10 pixels, text #E8EDF2 size 14, accent #FFB000. It must look right from 1280x800 to 2560x1600 and with display scaling of 100 to 200 percent. It sends `chosen(view)`.
- `tools/look/cameras.tscn`: the world from `field.gd` plus one 737 that flies a straight 3 degree path to runway 20R, touches down 520 m past its start, slows down at 2 m/s2. Arguments: `cam=chase at=SECONDS out=FILE`, several pairs in one run. Without arguments it is playable.

## Tests, `tests/test_cameras.gd`, without graphics

1. A script of trackpad events alone, only wheel, Ctrl and wheel, left button and motion, reaches every camera (by clicking the bar) and zooms, turns and moves each one.
2. After the last event each camera rests within 2 percent of its end value in 0.3 s, at 30, 60 and 165 frames a second, and the end values agree within 2 percent between those rates.
3. Over 2,000 random wishes no camera goes below its lowest height or into a building.
4. Pinch steps of 1.0 every 35 ms give a zoom speed that varies by less than 15 percent from frame to frame once moving.
5. Following a target at 80 m/s in a straight line, the aircraft's place in the picture moves less than half a pixel from frame to frame in chase and gear.

## Limits

This machine has 4 cores and no graphics chip, and another job shares it: one picture takes about 40 seconds, further ones 15 to 25. Draw several in one run at 1600x900 with `grass=0`, in the background with a log file, and only when you need to look.

## Finished when

The five tests pass, `$G --headless --path . --script res://tests/run.gd -- modules` shows 0 failed, you looked at one picture of each camera in flight and one on the runway (name what is wrong, fix it, look again), and the branch is committed.

## Report

What changed, the last lines of the test output, the paths of your last pictures, and what still feels or looks wrong. Ten lines at most.
