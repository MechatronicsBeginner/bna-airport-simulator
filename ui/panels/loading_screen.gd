class_name LoadingScreen
extends ColorRect
## What the player sees while the airport is built.

var _bar: ProgressBar
var _doing: Label


func _init(k: float) -> void:
	name = "LoadingScreen"
	color = Color(0.045, 0.058, 0.078)
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var middle: CenterContainer = CenterContainer.new()
	middle.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(middle)
	var rows: VBoxContainer = VBoxContainer.new()
	rows.add_theme_constant_override("separation", roundi(10.0 * k))
	middle.add_child(rows)
	rows.add_child(UiStyle.label("BNA Airport Simulator", k, 30))
	rows.add_child(UiStyle.label("Nashville International", k, 16, UiStyle.QUIET))
	_bar = ProgressBar.new()
	_bar.show_percentage = false
	_bar.max_value = 1.0
	_bar.custom_minimum_size = Vector2(420.0, 5.0) * k
	_bar.add_theme_stylebox_override("background", UiStyle.box(Color(UiStyle.INK, 0.12), 3.0 * k, 0.0))
	_bar.add_theme_stylebox_override("fill", UiStyle.box(UiStyle.ACCENT, 3.0 * k, 0.0))
	rows.add_child(_bar)
	_doing = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	rows.add_child(_doing)


func show_progress(share: float, doing: String) -> void:
	_bar.value = share
	_doing.text = "" if doing == "" else "Building %s" % doing
