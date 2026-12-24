class_name PictureTest
extends PanelContainer
## Switches off one part of the picture after the other, to find out which of them causes a fault that only the player's machine shows.
## A label says what is off, and the report notes it.

## Tells what is off now, "nothing" when all is on again.
signal switched(what: String)

const PARTS: Array[String] = ["nothing", "reflections", "glow", "smooth edges", "heat shimmer", "repair of broken pixels"]

var _rig: CameraRig
var _part: int = 0
var _label: Label
## Puts back what is off.
var _undo: Callable = Callable()


func _init(rig: CameraRig, k: float) -> void:
	name = "PictureTest"
	_rig = rig
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	_label = UiStyle.label("", k)
	add_child(_label)


func next() -> void:
	_show(posmod(_part + 1, PARTS.size()))


## Everything on again. Call it before the light changes, because that makes new settings.
func stop() -> void:
	if _part != 0:
		_show(0)


func _show(part: int) -> void:
	if _undo.is_valid():
		_undo.call()
	_undo = Callable()
	_part = part
	var world: Environment = _rig.get_world_3d().environment
	var picture: Viewport = _rig.get_viewport()
	match PARTS[part]:
		"reflections":
			_undo = _set_all(world, {"ssr_enabled": false})
		"glow":
			_undo = _set_all(world, {"glow_enabled": false})
		"smooth edges":
			_undo = _set_all(picture, {"msaa_3d": Viewport.MSAA_DISABLED, "screen_space_aa": Viewport.SCREEN_SPACE_AA_DISABLED})
		"heat shimmer":
			HeatHaze.shown = false
			_undo = func() -> void: HeatHaze.shown = true
		"repair of broken pixels":
			if _rig.clean != null:
				_undo = _set_all(_rig.clean, {"enabled": false})
	visible = part != 0
	_label.text = "Test %d of %d. Switched off: %s. T for the next one." % [part, PARTS.size() - 1, PARTS[part]]
	switched.emit(PARTS[part])


## Sets the properties of a thing and returns what puts the old ones back.
static func _set_all(thing: Object, wanted: Dictionary[String, Variant]) -> Callable:
	var old: Dictionary[String, Variant] = {}
	for property: String in wanted:
		old[property] = thing.get(property)
		thing.set(property, wanted[property])
	return func() -> void:
		for property: String in old:
			thing.set(property, old[property])
