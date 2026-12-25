class_name CameraContext
extends RefCounted
## What every camera may know about the world this frame. The rig fills it.

## East and north in metres give the height of the ground.
var ground: Callable
## East and north in metres give the height of the roof above the ground, 0 in the open.
var roof: Callable
## The same with jet bridges: the height of whatever can hide an aircraft.
var screen: Callable
var delta: float = 0.0
## Picture width divided by height.
var aspect: float = 1.6
var has_target: bool = false
## The aircraft's transform, read once this frame.
var place: Transform3D = Transform3D.IDENTITY
## Metres from nose to tail.
var length: float = 39.5
## Compass heading of the aircraft in radians.
var heading: float = 0.0
var touchdown: Vector3 = Vector3.ZERO
var runway_heading: float = 0.0
## Metres from the touchdown point to the far end of the runway.
var runway_beyond: float = 0.0
var tower: Vector3 = Vector3(0.0, 60.0, 0.0)


## Height of the ground under a point in the engine's axes.
func ground_at(point: Vector3) -> float:
	return float(ground.call(point.x, -point.z))
