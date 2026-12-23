class_name CameraPose
extends RefCounted
## Where one camera wants to be this frame, and the limits the rig has to keep for it.

var position: Vector3 = Vector3.ZERO
## The point to look at; the rig turns to it after it has moved the camera out of the way.
var aim: Vector3 = Vector3.ZERO
## Vertical lens angle in degrees.
var fov: float = 45.0
## Metres.
var near: float = 1.0
## Lowest height over the ground, in metres.
var room: float = 1.5
## True for a camera that sits inside a building: it is not pushed out and it does not glide.
var indoors: bool = false
