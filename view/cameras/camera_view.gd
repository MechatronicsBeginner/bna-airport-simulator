class_name CameraView
extends RefCounted
## One camera. It keeps the framing the player chose and turns wishes into a pose.
##
## A new camera is a new file with these three functions and one line in CameraRig.


## Called when the player chooses this camera or selects another aircraft.
func enter(_context: CameraContext) -> void:
	pass


## Back to the framing the camera started with.
func reset() -> void:
	pass


func update(_context: CameraContext, _wishes: CameraWishes) -> CameraPose:
	return CameraPose.new()


## The unit vector of a compass azimuth (clockwise from north) and a pitch (upwards), in radians.
static func direction(azimuth: float, pitch: float) -> Vector3:
	return Vector3(sin(azimuth) * cos(pitch), sin(pitch), -cos(azimuth) * cos(pitch))


static func azimuth_of(vector: Vector3) -> float:
	return atan2(vector.x, -vector.z)


static func pitch_of(vector: Vector3) -> float:
	return atan2(vector.y, Vector2(vector.x, vector.z).length())


## The share of the way to go this frame towards a value that is closed in on with this time constant.
static func ease_share(delta: float, time: float) -> float:
	return 1.0 - exp(-delta / time)
