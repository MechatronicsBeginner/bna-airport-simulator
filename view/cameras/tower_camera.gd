class_name TowerCamera
extends CameraView
## The eyes of a controller in the tower cab: they follow the selected aircraft until turned by hand.

## Vertical lens angle limits in degrees.
const LONGEST: float = 4.0
const WIDEST: float = 60.0
const FIRST_LENS: float = 14.0
## While the eyes follow an aircraft, the picture is this many of its lengths high, however far it is away. The player zooms from there.
const LENGTHS: float = 4.0
const LOWEST_ANGLE: float = -1.0
const HIGHEST_ANGLE: float = 0.5
## Turning by two fingers slows with a long lens, down to this share.
const SLOWEST_TURN: float = 0.15
## The lens angle in degrees at which two fingers turn at full speed.
const FULL_TURN_LENS: float = 40.0
## The cab's own walls lie nearer than this, in metres.
const NEAR: float = 9.0

var _azimuth: float = 0.0
var _pitch: float = -0.08
var _lens: float = FIRST_LENS
## What the player made of the lens that shows the aircraft: 1 leaves it alone.
var _zoomed: float = 1.0
var _by_hand: bool = false
var _looked: bool = false


func enter(context: CameraContext) -> void:
	_by_hand = false
	if not _looked:
		var towards: Vector3 = context.touchdown - context.tower
		_azimuth = azimuth_of(towards)
		_pitch = pitch_of(towards)
		_looked = true


func reset() -> void:
	_lens = FIRST_LENS
	_zoomed = 1.0
	_by_hand = false
	_looked = false


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	var pulled: bool = not is_zero_approx(wishes.turn) or not wishes.look.is_zero_approx()
	_by_hand = _by_hand or pulled
	_lens = clampf(_lens * exp(-wishes.zoom), LONGEST, WIDEST)
	if context.has_target and not _by_hand:
		var towards: Vector3 = context.place.origin - context.tower
		_azimuth = azimuth_of(towards)
		_pitch = pitch_of(towards)
		var fitting: float = rad_to_deg(2.0 * atan(LENGTHS * context.length * 0.5 / towards.length()))
		_lens = clampf(fitting * _zoomed * exp(-wishes.zoom), LONGEST, WIDEST)
		# a lens at its limit is no wish of the player's
		if not is_zero_approx(wishes.zoom):
			_zoomed = _lens / fitting
	var height: float = deg_to_rad(_lens)
	_azimuth = wrapf(_azimuth + wishes.turn * clampf(_lens / FULL_TURN_LENS, SLOWEST_TURN, 1.0) - wishes.look.x * height, -PI, PI)
	_pitch = clampf(_pitch + wishes.look.y * height, LOWEST_ANGLE, HIGHEST_ANGLE)
	var pose: CameraPose = CameraPose.new()
	pose.position = context.tower
	pose.aim = context.tower + direction(_azimuth, _pitch) * 100.0
	pose.fov = _lens
	pose.near = NEAR
	pose.indoors = true
	return pose
