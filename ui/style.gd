class_name UiStyle
extends RefCounted
## The look that all panels share: dark glass, light text and one amber accent, as on the camera bar.

const INK: Color = CameraBar.TEXT
const QUIET: Color = Color(0.9098, 0.9294, 0.949, 0.62)
const ACCENT: Color = CameraBar.ACCENT
const GOOD: Color = Color(0.45, 0.85, 0.55)
const BAD: Color = Color(1.0, 0.45, 0.38)
## Pixels at 100 percent scaling. A button stays 44 pixels high at 125 percent.
const TEXT_SIZE: int = 14
const SMALL_SIZE: int = 12
const LARGE_SIZE: int = 22
const BUTTON_HEIGHT: float = 36.0
const CORNER: float = 10.0
const EDGE: float = 14.0


## `k` is the display scaling: 1.25 on the laptop.
static func theme(k: float) -> Theme:
	var out: Theme = Theme.new()
	out.default_font_size = roundi(TEXT_SIZE * k)
	out.set_stylebox("panel", "PanelContainer", box(CameraBar.PANEL, CORNER * k, 12.0 * k))
	out.set_color("font_color", "Label", INK)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
		out.set_color(state, "Button", ACCENT if state.contains("pressed") else INK)
	out.set_color("font_disabled_color", "Button", Color(INK, 0.35))
	out.set_stylebox("normal", "Button", _button(Color(INK, 0.07), Color(INK, 0.0), k))
	out.set_stylebox("hover", "Button", _button(Color(INK, 0.14), Color(INK, 0.0), k))
	out.set_stylebox("pressed", "Button", _button(Color(ACCENT, 0.16), ACCENT, k))
	out.set_stylebox("hover_pressed", "Button", _button(Color(ACCENT, 0.22), ACCENT, k))
	out.set_stylebox("disabled", "Button", _button(Color(INK, 0.03), Color(INK, 0.0), k))
	out.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	for kind: String in ["HBoxContainer", "VBoxContainer"]:
		out.set_constant("separation", kind, roundi(8.0 * k))
	for way: String in ["h_separation", "v_separation"]:
		out.set_constant(way, "HFlowContainer", roundi(6.0 * k))
		out.set_constant(way, "GridContainer", roundi(6.0 * k))
	return out


static func box(colour: Color, corner: float, padding: float) -> StyleBoxFlat:
	var out: StyleBoxFlat = StyleBoxFlat.new()
	out.bg_color = colour
	out.set_corner_radius_all(roundi(corner))
	out.set_content_margin_all(padding)
	return out


## A button that never takes the keyboard, so that Space, Tab and the arrows always reach the game.
static func button(text: String, k: float, toggles: bool = false) -> Button:
	var out: Button = Button.new()
	out.text = text
	out.toggle_mode = toggles
	out.focus_mode = Control.FOCUS_NONE
	out.custom_minimum_size = Vector2(BUTTON_HEIGHT, BUTTON_HEIGHT) * k
	return out


static func label(text: String, k: float, size: int = TEXT_SIZE, colour: Color = INK) -> Label:
	var out: Label = Label.new()
	out.text = text
	out.add_theme_font_size_override("font_size", roundi(size * k))
	out.add_theme_color_override("font_color", colour)
	return out


static func _button(fill: Color, line: Color, k: float) -> StyleBoxFlat:
	var out: StyleBoxFlat = box(fill, 7.0 * k, 0.0)
	out.content_margin_left = 11.0 * k
	out.content_margin_right = 11.0 * k
	out.border_color = line
	out.set_border_width_all(maxi(roundi(1.5 * k), 1) if line.a > 0.0 else 0)
	return out
