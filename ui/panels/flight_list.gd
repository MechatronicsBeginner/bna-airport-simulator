class_name FlightList
extends PanelContainer
## Every flight at the airport: who it is, what its crew is doing, at which gate, and until when. A click follows it with the camera.

signal chosen(number: int)

const GROUPS: Array[String] = ["Arriving", "At the gates", "Leaving"]
## Pixels at 100 percent scaling: flight, gate, what it does, until when.
const WIDTHS: Array[float] = [148.0, 40.0, 172.0, 124.0]
const ROW_HEIGHT: float = UiStyle.BUTTON_HEIGHT
const PADDING: float = 8.0
const CHIP: float = 10.0
## Seconds between two looks at the flights. Faster changes cannot be read.
const EVERY: float = 0.5


class Row:
	extends RefCounted
	var button: Button
	var chip: ColorRect
	var cells: Array[Label] = []
	var number: int = 0


## Pixels from the panel's upper edge to where it has to end. What does not fit scrolls.
var room: float = 600.0:
	set(value):
		if value != room:
			room = value
			fit()

var _k: float
var _wait: float = 0.0
var _colours: Dictionary[String, Color] = {}
var _titles: Array[Label] = []
var _boxes: Array[VBoxContainer] = []
var _rows: Array[Array] = [[], [], []]
var _scroll: ScrollContainer
var _inside: VBoxContainer
var _followed: int = 0


## `airlines` gives each name its colour.
func _init(k: float, airlines: Array[Airline]) -> void:
	name = "FlightList"
	_k = k
	for airline: Airline in airlines:
		_colours[airline.name] = airline.colour
	_scroll = ScrollContainer.new()
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	add_child(_scroll)
	_inside = VBoxContainer.new()
	_inside.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.add_child(_inside)
	for group: String in GROUPS:
		var title: Label = UiStyle.label(group, k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
		_inside.add_child(title)
		_titles.append(title)
		var box: VBoxContainer = VBoxContainer.new()
		box.add_theme_constant_override("separation", roundi(2.0 * k))
		_inside.add_child(box)
		_boxes.append(box)


## `states` gives the aircraft on screen by number, `to_go` their way to the threshold in metres. `time` is in milliseconds of game time.
func show_flights(visits: Array[Visit], states: Callable, to_go: Callable, followed: int, time: float, delta: float) -> void:
	_wait -= delta
	if _wait > 0.0:
		return
	_wait = EVERY
	var sorted: Array[Array] = [[], [], []]
	for visit: Visit in visits:
		sorted[_group_of(visit)].append(visit)
	for group: int in GROUPS.size():
		sorted[group].sort_custom(func(one: Visit, other: Visit) -> bool: return _order(one) < _order(other))
		_titles[group].text = "%s, %d" % [GROUPS[group], sorted[group].size()]
		for index: int in maxi(sorted[group].size(), _rows[group].size()):
			if index >= _rows[group].size():
				_rows[group].append(_new_row(_boxes[group]))
			var row: Row = _rows[group][index]
			row.button.visible = index < sorted[group].size()
			if row.button.visible:
				_fill(row, sorted[group][index], states, to_go, followed, time)
			if row.button.visible and followed != _followed and row.number == followed:
				_followed = followed
				# the rows find their places at the end of this picture
				_scroll.ensure_control_visible.call_deferred(row.button)
	fit()


## Takes as much room as the flights need, but not more than there is.
func fit() -> void:
	if not is_node_ready():
		return
	var needs: Vector2 = _inside.get_combined_minimum_size()
	var frame: float = get_theme_stylebox("panel").get_minimum_size().y
	_scroll.custom_minimum_size = Vector2(needs.x + 14.0 * _k, clampf(room - frame, 0.0, needs.y))


## The next look comes with the next picture.
func look_again() -> void:
	_wait = 0.0


static func _group_of(visit: Visit) -> int:
	if visit.phase < Visit.Phase.PARKED:
		return 0
	return 1 if visit.phase == Visit.Phase.PARKED else 2


## Whoever has something to do next stands on top.
static func _order(visit: Visit) -> int:
	match _group_of(visit):
		0:
			return -visit.phase * 1000000 + visit.number
		1:
			return visit.ready_at
	return -visit.phase * 1000000 + visit.place * 10000 + visit.number


func _fill(row: Row, visit: Visit, states: Callable, to_go: Callable, followed: int, time: float) -> void:
	var state: AircraftState = states.call(visit.number)
	row.number = visit.number
	row.chip.color = _colours.get(visit.airline, UiStyle.INK)
	row.cells[0].text = visit.callsign
	row.cells[1].text = visit.gate
	row.cells[2].text = FlightWords.doing(visit, state, time)
	row.cells[3].text = FlightWords.until(visit, state, float(to_go.call(state)) if state != null else 0.0, time)
	# nobody can look at an aircraft that is still on its way here
	row.button.disabled = state == null
	row.button.set_pressed_no_signal(visit.number == followed)


func _new_row(box: VBoxContainer) -> Row:
	var row: Row = Row.new()
	row.button = UiStyle.button("", _k, true)
	row.button.custom_minimum_size = Vector2(0.0, ROW_HEIGHT * _k)
	for wide: float in WIDTHS:
		row.button.custom_minimum_size.x += wide * _k
	row.button.custom_minimum_size.x += (CHIP + 6.0 * PADDING) * _k
	row.button.pressed.connect(func() -> void: chosen.emit(row.number); look_again())
	box.add_child(row.button)
	var line: HBoxContainer = HBoxContainer.new()
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.add_theme_constant_override("separation", roundi(PADDING * _k))
	row.button.add_child(line)
	line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	line.offset_left = PADDING * _k
	row.chip = ColorRect.new()
	row.chip.custom_minimum_size = Vector2(CHIP, CHIP) * _k
	row.chip.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.add_child(row.chip)
	for index: int in WIDTHS.size():
		var cell: Label = UiStyle.label("", _k, UiStyle.TEXT_SIZE, UiStyle.INK if index < 2 else UiStyle.QUIET)
		cell.custom_minimum_size.x = WIDTHS[index] * _k
		cell.clip_text = true
		cell.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		cell.size_flags_vertical = Control.SIZE_FILL
		cell.mouse_filter = Control.MOUSE_FILTER_IGNORE
		line.add_child(cell)
		row.cells.append(cell)
	return row
