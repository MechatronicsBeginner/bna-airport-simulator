class_name SkipOverlay
extends ColorRect
## Opaque progress screen shown while SkipAhead runs. Hides the world completely and offers no cancel button.

const CARD_WIDTH: float = 400.0
const BAR_HEIGHT: float = 18.0
const TITLES: Dictionary[SkipAhead.Goal, String] = {
	SkipAhead.Goal.LANDING: "Skipping to next landing",
	SkipAhead.Goal.MORNING: "Skipping to next morning",
	SkipAhead.Goal.PROBLEM: "Searching for next problem",
	SkipAhead.Goal.SEASON: "Skipping to end of season",
	SkipAhead.Goal.TIME: "Skipping ahead",
}

var _title: Label
var _bar: ProgressBar
var _percent: Label


func _init(k: float) -> void:
	name = "SkipOverlay"
	color = Color(0.05, 0.06, 0.08, 1.0)
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false

	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(center)

	var card: PanelContainer = PanelContainer.new()
	card.custom_minimum_size.x = CARD_WIDTH * k
	center.add_child(card)

	var box: VBoxContainer = VBoxContainer.new()
	box.add_theme_constant_override("separation", roundi(10.0 * k))
	card.add_child(box)

	_title = UiStyle.label("Skipping ahead", k, 18, UiStyle.INK)
	box.add_child(_title)

	_bar = ProgressBar.new()
	_bar.min_value = 0.0
	_bar.max_value = 100.0
	_bar.show_percentage = false
	_bar.custom_minimum_size.y = BAR_HEIGHT * k
	_bar.add_theme_stylebox_override("background", UiStyle.box(Color(UiStyle.INK, 0.14), 5.0 * k, 0.0))
	_bar.add_theme_stylebox_override("fill", UiStyle.box(UiStyle.ACCENT, 5.0 * k, 0.0))
	box.add_child(_bar)

	_percent = UiStyle.label("0%", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	box.add_child(_percent)


## Opens the overlay for a given SkipAhead goal.
func begin(goal: SkipAhead.Goal) -> void:
	_title.text = TITLES.get(goal, "Skipping ahead")
	set_progress(0.0)
	visible = true


## Updates the progress bar from skip.share() (0 to 1).
func set_progress(share: float) -> void:
	var clamped: float = clampf(share, 0.0, 1.0)
	_bar.value = clamped * 100.0
	_percent.text = "%d%%" % roundi(clamped * 100.0)
