class_name CameraWishes
extends RefCounted
## What the player asks of the camera in one frame, with no knowledge of the device that asked.

## Natural logarithm of the wanted magnification; positive comes closer.
var zoom: float = 0.0
## Radians to go round what you look at; positive goes to the viewer's right, so the near side moves left.
var turn: float = 0.0
## A pull on the scene in picture heights: x to the right, y down. The scene follows it.
var look: Vector2 = Vector2.ZERO
## Seconds of travel at full speed: x to the right, y ahead.
var move: Vector2 = Vector2.ZERO
## The pointer in picture heights from the middle of the picture: x to the right, y down.
var pointer: Vector2 = Vector2.ZERO
