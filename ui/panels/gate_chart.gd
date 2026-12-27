class_name GateChart
extends PanelContainer
## Timeline of all 27 gates: 30 minutes ago to 90 minutes ahead, drawn on one Control so it stays under 1 ms.
## A tap selects a row and shows its flight details; a second tap or the Follow button follows the aircraft.

signal chosen(number: int)

const MINUTES_BEFORE: float = 30.0
const MINUTES_AFTER: float = 90.0
const SPAN_SECONDS: float = (MINUTES_BEFORE + MINUTES_AFTER) * 60.0
const TICK_MINUTES: int = 30
const GRID_MINUTES: int = 15
const EVERY: float = 0.5
const ROW_HEIGHT: float = 40.0
const LABEL_WIDTH: float = 194.0
const TIMELINE_WIDTH: float = 640.0
const HEADER_HEIGHT: float = 28.0
const BAR_HEIGHT: float = 4.0
const BAR_GAP: float = 2.0
const EXPECTED_BAR_HEIGHT: float = 10.0
const CHIP_SIZE: float = 8.0
const PADDING: float = 8.0
const SCROLL_ALLOWANCE: float = 16.0
const TAP_SLACK: float = 6.0
const CHAINS: Array[String] = ["passengers", "bags", "fuel", "catering", "push"]
const CHAIN_COLOURS: Dictionary[String, Color] = {
	"passengers": Color(0.55, 0.72, 0.90, 0.85),
	"bags": Color(0.62, 0.82, 0.66, 0.85),
	"fuel": Color(0.84, 0.70, 0.55, 0.85),
	"catering": Color(0.76, 0.64, 0.86, 0.85),
	"push": Color(0.82, 0.84, 0.88, 0.85),
}
const EXPECTED_COLOUR: Color = Color(0.9098, 0.9294, 0.949, 0.28)
const GRID_COLOUR: Color = Color(0.9098, 0.9294, 0.949, 0.08)
const TICK_COLOUR: Color = Color(0.9098, 0.9294, 0.949, 0.18)
const ROW_ALT_COLOUR: Color = Color(0.9098, 0.9294, 0.949, 0.03)
const SELECTED_COLOUR: Color = Color(0.95, 0.65, 0.2, 0.14)
const LEGEND: String = "Bars from the top: passengers, bags, fuel, catering, push. An orange one makes the flight late. " \
		+ "White line: planned. Green or red: expected."
const PLAN_COLOUR: Color = Color(0.9098, 0.9294, 0.949, 0.88)

## Pixels from the panel's upper edge to where it has to end. What does not fit scrolls.
var room: float = 600.0:
	set(value):
		if value != room:
			room = value
			fit()

var _k: float
var _ops: OpsModule
var _gates: PackedStringArray = []
var _colours: Dictionary[String, Color] = {}
var _header: Control
var _scroll: ScrollContainer
var _canvas: Control
var _detail: PanelContainer
var _detail_title: Label
var _detail_times: Label
var _detail_reason: Label
var _follow_button: Button
var _notice: Label
var _legend: Label
var _wait: float = 0.0
var _moment_ms: float = 0.0
var _sim_now: int = 0
var _works: Dictionary[String, GateWork] = {}
var _visits: Array[Visit] = []
var _has_state: Callable = Callable()
var _selected_row: int = -1
var _selected_number: int = 0
var _selected_gate: String = ""
var _pressed_at: Vector2 = Vector2.ZERO
var _pressing: bool = false
var _last_draw_usec: int = 0


func _init(k: float, ops: OpsModule) -> void:
	name = "GateChart"
	_k = k
	_ops = ops
	for airline: Airline in ops.airlines:
		_colours[airline.name] = airline.colour
		for gate: String in airline.gates:
			if gate not in _gates:
				_gates.append(gate)
	_gates = sort_gates(_gates)

	var root: VBoxContainer = VBoxContainer.new()
	root.add_theme_constant_override("separation", roundi(6.0 * k))
	add_child(root)

	_header = Control.new()
	_header.name = "Header"
	_header.custom_minimum_size = Vector2((LABEL_WIDTH + TIMELINE_WIDTH + SCROLL_ALLOWANCE) * k, HEADER_HEIGHT * k)
	_header.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_header.draw.connect(_draw_header)
	root.add_child(_header)

	_scroll = ScrollContainer.new()
	_scroll.name = "Scroll"
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	root.add_child(_scroll)

	_canvas = Control.new()
	_canvas.name = "Canvas"
	_canvas.custom_minimum_size = Vector2((LABEL_WIDTH + TIMELINE_WIDTH) * k, _gates.size() * ROW_HEIGHT * k)
	_canvas.mouse_filter = Control.MOUSE_FILTER_STOP
	_canvas.draw.connect(_draw_canvas)
	_canvas.gui_input.connect(_on_canvas_input)
	_scroll.add_child(_canvas)

	_legend = UiStyle.label(LEGEND, k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	_legend.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_legend.custom_minimum_size.x = (LABEL_WIDTH + TIMELINE_WIDTH) * k
	root.add_child(_legend)

	_notice = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.ACCENT)
	_notice.visible = false
	root.add_child(_notice)

	_detail = PanelContainer.new()
	_detail.name = "Detail"
	_detail.add_theme_stylebox_override("panel", UiStyle.box(Color(UiStyle.INK, 0.06), 7.0 * k, 8.0 * k))
	root.add_child(_detail)
	var detail_row: HBoxContainer = HBoxContainer.new()
	_detail.add_child(detail_row)
	var texts: VBoxContainer = VBoxContainer.new()
	texts.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	texts.add_theme_constant_override("separation", roundi(2.0 * k))
	detail_row.add_child(texts)
	_detail_title = UiStyle.label("Tap a gate for flight details.", k, UiStyle.TEXT_SIZE, UiStyle.INK)
	_detail_times = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	_detail_reason = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	texts.add_child(_detail_title)
	texts.add_child(_detail_times)
	texts.add_child(_detail_reason)
	_follow_button = UiStyle.button("Follow", k)
	_follow_button.disabled = true
	_follow_button.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_follow_button.pressed.connect(func() -> void:
		if _selected_number > 0:
			chosen.emit(_selected_number))
	detail_row.add_child(_follow_button)


## Sorts gate names with numbers as numbers so B2 comes before B10.
static func sort_gates(gates: PackedStringArray) -> PackedStringArray:
	var items: Array[String] = []
	for gate: String in gates:
		items.append(gate)
	items.sort_custom(func(one: String, other: String) -> bool:
		var a: Array = _split_gate(one)
		var b: Array = _split_gate(other)
		if a[0] != b[0]:
			return String(a[0]) < String(b[0])
		if a[1] != b[1]:
			return int(a[1]) < int(b[1])
		return one < other)
	return PackedStringArray(items)


static func _split_gate(gate: String) -> Array:
	var cut: int = 0
	while cut < gate.length() and not gate.substr(cut, 1).is_valid_int():
		cut += 1
	return [gate.left(cut), gate.substr(cut).to_int() if cut < gate.length() else 0]


## Updates chart data at most twice a second unless look_again() was called.
func show_gates(visits: Array[Visit], works: Dictionary[String, GateWork], moment_ms: float, sim_now: int,
		delta: float, has_state: Callable = Callable()) -> void:
	_wait -= delta
	if _wait > 0.0:
		return
	_wait = EVERY
	_visits = visits
	_works = works
	_moment_ms = moment_ms
	_sim_now = sim_now
	_has_state = has_state
	_update_detail()
	_header.queue_redraw()
	_canvas.queue_redraw()
	fit()


## Forces the next update on the very next call.
func look_again() -> void:
	_wait = 0.0


## Shows a short message above the detail bar (for example when no problem came up in a season).
func show_notice(text: String) -> void:
	_notice.text = text
	_notice.visible = text != ""
	fit()


## Selects the gate and flight described in an entry of ops.problems.
func focus_problem(problem: Dictionary) -> void:
	var gate: String = str(problem.get("gate", ""))
	var number: int = int(problem.get("number", 0))
	var index: int = _gates.find(gate)
	if index >= 0:
		_selected_row = index
		_selected_gate = gate
		_selected_number = number
		# the rows have their places only after the next picture
		if is_inside_tree():
			get_tree().process_frame.connect(_ensure_row_visible.bind(index), CONNECT_ONE_SHOT)
	var cause: String = str(problem.get("cause", ""))
	var who: String = str(problem.get("callsign", ""))
	var when_text: String = FlightWords.day_clock(float(problem.get("time", _sim_now)))
	show_notice("Problem at %s: %s at gate %s. %s" % [when_text, who, gate, FlightWords.delay_sentence(cause)])
	_wait = 0.0
	_update_detail()
	_canvas.queue_redraw()


## Fits the scroll area inside `room` while keeping the time header and details visible.
func fit() -> void:
	if not is_node_ready():
		return
	var frame: float = get_theme_stylebox("panel").get_minimum_size().y
	var header_h: float = _header.custom_minimum_size.y
	var detail_h: float = _detail.get_combined_minimum_size().y
	var notice_h: float = (_notice.get_combined_minimum_size().y + 6.0 * _k) if _notice.visible else 0.0
	var gaps: float = 24.0 * _k + _legend.get_combined_minimum_size().y
	var available: float = maxf(room - frame - header_h - detail_h - notice_h - gaps, ROW_HEIGHT * _k)
	var needs_h: float = _gates.size() * ROW_HEIGHT * _k
	_scroll.custom_minimum_size = Vector2((LABEL_WIDTH + TIMELINE_WIDTH + SCROLL_ALLOWANCE) * _k, minf(available, needs_h))


## Returns all gate names in sorted row order.
func gates() -> PackedStringArray:
	return _gates


## Returns the currently selected gate name, or "" if none.
func selected_gate() -> String:
	return _selected_gate


## Returns the currently selected flight number, or 0 if none.
func selected_number() -> int:
	return _selected_number


## Returns the canvas Control that draws the rows, for tests.
func canvas() -> Control:
	return _canvas


## Returns the detail bar text summary, for tests.
func detail_text() -> String:
	return " | ".join([_detail_title.text, _detail_times.text, _detail_reason.text])


## Returns the microseconds spent in the last _draw_canvas call.
func last_draw_usec() -> int:
	return _last_draw_usec


## Selects a gate row by name as if tapped once (or emits chosen on a second tap).
func tap_gate(gate: String) -> void:
	var index: int = _gates.find(gate)
	if index >= 0:
		_handle_row_tap(index)


func _ensure_row_visible(index: int) -> void:
	var top: float = index * ROW_HEIGHT * _k
	var bottom: float = top + ROW_HEIGHT * _k
	var view_h: float = maxf(_scroll.size.y, _scroll.custom_minimum_size.y)
	if top < _scroll.scroll_vertical:
		_scroll.scroll_vertical = int(top)
	elif bottom > _scroll.scroll_vertical + view_h:
		_scroll.scroll_vertical = int(bottom - view_h)


func _on_canvas_input(event: InputEvent) -> void:
	var button: InputEventMouseButton = event as InputEventMouseButton
	if button != null and button.button_index == MOUSE_BUTTON_LEFT:
		if button.pressed:
			_pressing = true
			_pressed_at = button.position
		elif _pressing:
			_pressing = false
			if button.position.distance_to(_pressed_at) <= TAP_SLACK * _k:
				var index: int = int(button.position.y / (ROW_HEIGHT * _k))
				if index >= 0 and index < _gates.size():
					_handle_row_tap(index)
				_canvas.accept_event()


func _handle_row_tap(index: int) -> void:
	var gate: String = _gates[index]
	var active: Visit = _primary_visit(gate)
	var number: int = active.number if active != null else 0
	if _selected_row == index and _selected_number > 0 and _selected_number == number:
		chosen.emit(_selected_number)
		return
	_selected_row = index
	_selected_gate = gate
	_selected_number = number
	_update_detail()
	_canvas.queue_redraw()


func _primary_visit(gate: String) -> Visit:
	if _works.has(gate):
		var work_num: int = _works[gate].number
		for visit: Visit in _visits:
			if visit.number == work_num:
				return visit
	var soonest: Visit = null
	for visit: Visit in _visits:
		if visit.gate != gate:
			continue
		if visit.phase == Visit.Phase.PARKED:
			return visit
		if visit.phase < Visit.Phase.PARKED and (soonest == null or visit.due_in < soonest.due_in):
			soonest = visit
	return soonest


func _time_to_x(seconds: float) -> float:
	var now_s: float = _moment_ms / float(SimTime.SECOND)
	var start_s: float = now_s - MINUTES_BEFORE * 60.0
	return LABEL_WIDTH * _k + clampf((seconds - start_s) / SPAN_SECONDS, 0.0, 1.0) * TIMELINE_WIDTH * _k


func _in_window(begin_s: float, end_s: float) -> Vector2:
	var now_s: float = _moment_ms / float(SimTime.SECOND)
	var start_s: float = now_s - MINUTES_BEFORE * 60.0
	var finish_s: float = now_s + MINUTES_AFTER * 60.0
	return Vector2(maxf(begin_s, start_s), minf(end_s, finish_s))


func _draw_header() -> void:
	var font: Font = get_theme_default_font()
	var font_size: int = roundi(UiStyle.SMALL_SIZE * _k)
	var baseline: float = HEADER_HEIGHT * _k * 0.72
	_header.draw_string(font, Vector2(PADDING * _k, baseline), "Gate", HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, UiStyle.QUIET)
	var now_s: float = _moment_ms / float(SimTime.SECOND)
	var start_min: int = -int(MINUTES_BEFORE)
	var end_min: int = int(MINUTES_AFTER)
	for offset_min: int in range(start_min, end_min + 1, TICK_MINUTES):
		var x: float = _time_to_x(now_s + offset_min * 60.0)
		var label_text: String = "Now" if offset_min == 0 else FlightWords.clock((now_s + offset_min * 60.0) * SimTime.SECOND)
		var colour: Color = UiStyle.ACCENT if offset_min == 0 else UiStyle.QUIET
		var align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_CENTER
		var draw_x: float = x - 26.0 * _k
		if offset_min == start_min:
			align = HORIZONTAL_ALIGNMENT_LEFT
			draw_x = x
		elif offset_min == end_min:
			align = HORIZONTAL_ALIGNMENT_RIGHT
			draw_x = x - 52.0 * _k
		_header.draw_string(font, Vector2(draw_x, baseline), label_text, align, 52.0 * _k, font_size, colour)
		_header.draw_line(Vector2(x, HEADER_HEIGHT * _k - 4.0 * _k), Vector2(x, HEADER_HEIGHT * _k), colour, maxf(1.0 * _k, 1.0))


func _draw_canvas() -> void:
	var began: int = Time.get_ticks_usec()
	var font: Font = get_theme_default_font()
	var small_size: int = roundi(UiStyle.SMALL_SIZE * _k)
	var text_size: int = roundi(UiStyle.TEXT_SIZE * _k)
	var row_h: float = ROW_HEIGHT * _k
	var total_w: float = (LABEL_WIDTH + TIMELINE_WIDTH) * _k
	var now_s: float = _moment_ms / float(SimTime.SECOND)
	var start_s: float = now_s - MINUTES_BEFORE * 60.0
	var end_s: float = now_s + MINUTES_AFTER * 60.0

	var by_gate: Dictionary[String, Array] = {}
	for visit: Visit in _visits:
		if visit.phase <= Visit.Phase.PARKED or (_works.has(visit.gate) and visit.number == _works[visit.gate].number):
			var bucket: Array = by_gate.get_or_add(visit.gate, [])
			bucket.append(visit)

	for index: int in _gates.size():
		var gate: String = _gates[index]
		var y: float = index * row_h
		var row_rect: Rect2 = Rect2(0.0, y, total_w, row_h)
		if index == _selected_row:
			_canvas.draw_rect(row_rect, SELECTED_COLOUR)
		elif index % 2 == 1:
			_canvas.draw_rect(row_rect, ROW_ALT_COLOUR)
		_canvas.draw_line(Vector2(0.0, y + row_h), Vector2(total_w, y + row_h), GRID_COLOUR, 1.0)

		var work: GateWork = _works.get(gate)
		var gate_visits: Array = by_gate.get(gate, [])
		var work_visit: Visit = null
		for item: Variant in gate_visits:
			var visit: Visit = item as Visit
			if work != null and visit.number == work.number:
				work_visit = visit
			elif visit.phase < Visit.Phase.PARKED:
				var span: Vector2 = _in_window(visit.due_in / float(SimTime.SECOND), visit.due_out / float(SimTime.SECOND))
				if span.y > span.x:
					var x0: float = _time_to_x(span.x)
					var x1: float = _time_to_x(span.y)
					var bar_y: float = y + (row_h - EXPECTED_BAR_HEIGHT * _k) * 0.5
					_canvas.draw_rect(Rect2(x0, bar_y, maxf(x1 - x0, 2.0 * _k), EXPECTED_BAR_HEIGHT * _k), EXPECTED_COLOUR)
					if visit.due_out / float(SimTime.SECOND) > end_s:
						var arrow_pos: Vector2 = Vector2((LABEL_WIDTH + TIMELINE_WIDTH - 10.0) * _k, y + row_h * 0.65)
						_draw_arrow(font, arrow_pos, small_size, EXPECTED_COLOUR)

		if work != null:
			var top: float = y + (row_h - (CHAINS.size() * BAR_HEIGHT + (CHAINS.size() - 1) * BAR_GAP) * _k) * 0.5
			var critical: String = work_visit.critical if work_visit != null and _is_late(work_visit) else ""
			for chain_index: int in CHAINS.size():
				var chain: String = CHAINS[chain_index]
				if not work.chains.has(chain):
					continue
				var raw: Vector2 = work.chains[chain]
				var span: Vector2 = _in_window(raw.x, raw.y)
				if span.y <= span.x:
					continue
				var x0: float = _time_to_x(span.x)
				var x1: float = _time_to_x(span.y)
				var is_crit: bool = chain == critical
				var colour: Color = UiStyle.ACCENT if is_crit else CHAIN_COLOURS[chain]
				var bar_y: float = top + chain_index * (BAR_HEIGHT + BAR_GAP) * _k
				var h: float = (BAR_HEIGHT + (1.0 if is_crit else 0.0)) * _k
				_canvas.draw_rect(Rect2(x0, bar_y, maxf(x1 - x0, 2.0 * _k), h), colour)
			if work_visit != null:
				var due_s: float = work_visit.due_out / float(SimTime.SECOND)
				var ready_s: float = work_visit.ready_at / float(SimTime.SECOND)
				if due_s >= start_s and due_s <= end_s:
					var dx: float = _time_to_x(due_s)
					_canvas.draw_line(Vector2(dx, y + 4.0 * _k), Vector2(dx, y + row_h - 4.0 * _k), PLAN_COLOUR, maxf(1.5 * _k, 1.0))
				if ready_s >= start_s and ready_s <= end_s:
					var rx: float = _time_to_x(ready_s)
					var late: bool = _is_late(work_visit)
					var rc: Color = UiStyle.BAD if late else UiStyle.GOOD
					_canvas.draw_line(Vector2(rx, y + 6.0 * _k), Vector2(rx, y + row_h - 6.0 * _k), rc, maxf(2.0 * _k, 2.0))
				if due_s > end_s or ready_s > end_s:
					_draw_arrow(font, Vector2((LABEL_WIDTH + TIMELINE_WIDTH - 10.0) * _k, y + row_h * 0.65), small_size, UiStyle.QUIET)

		var label_visit: Visit = work_visit
		if label_visit == null and not gate_visits.is_empty():
			label_visit = gate_visits[0] as Visit
		var text_x: float = PADDING * _k
		if label_visit != null:
			var chip_color: Color = _colours.get(label_visit.airline, UiStyle.INK)
			_canvas.draw_rect(Rect2(text_x, y + 7.0 * _k, CHIP_SIZE * _k, CHIP_SIZE * _k), chip_color)
			text_x += (CHIP_SIZE + 6.0) * _k
		_canvas.draw_string(font, Vector2(text_x, y + 17.0 * _k), gate, HORIZONTAL_ALIGNMENT_LEFT, 48.0 * _k, text_size, UiStyle.INK)
		var sub_text: String = "Free"
		var sub_colour: Color = UiStyle.QUIET
		if work_visit != null:
			var tag: String = work_visit.callsign
			if work_visit.critical != "" and _is_late(work_visit):
				tag = "%s · %s" % [work_visit.callsign, work_visit.critical]
				sub_colour = UiStyle.ACCENT
			sub_text = tag
		elif label_visit != null:
			sub_text = "%s · %s" % [label_visit.callsign, "arriving" if label_visit.phase == Visit.Phase.APPROACH else "expected"]
		_canvas.draw_string(font, Vector2(PADDING * _k, y + 32.0 * _k), sub_text, HORIZONTAL_ALIGNMENT_LEFT,
				(LABEL_WIDTH - 2.0 * PADDING) * _k, small_size, sub_colour)

	for offset_min: int in range(-int(MINUTES_BEFORE), int(MINUTES_AFTER) + 1, GRID_MINUTES):
		var gx: float = _time_to_x(now_s + offset_min * 60.0)
		var is_major: bool = offset_min % TICK_MINUTES == 0
		var line_colour: Color = UiStyle.ACCENT if offset_min == 0 else (TICK_COLOUR if is_major else GRID_COLOUR)
		_canvas.draw_line(Vector2(gx, 0.0), Vector2(gx, _gates.size() * row_h), line_colour, maxf(1.5 * _k, 1.5) if offset_min == 0 else 1.0)

	_last_draw_usec = Time.get_ticks_usec() - began


## Only then one of the chains matters: as long as a flight is on time, its plan decides when it leaves.
static func _is_late(visit: Visit) -> bool:
	return visit.ready_at > visit.due_out + int(Services.ON_TIME * SimTime.SECOND)


func _draw_arrow(font: Font, pos: Vector2, font_size: int, colour: Color) -> void:
	_canvas.draw_string(font, pos, "▸", HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, colour)


func _update_detail() -> void:
	if _selected_row < 0 or _selected_row >= _gates.size():
		_detail_title.text = "Tap a gate for flight details."
		_detail_times.text = ""
		_detail_reason.text = ""
		_follow_button.disabled = true
		return
	var gate: String = _gates[_selected_row]
	var visit: Visit = _primary_visit(gate)
	if visit == null:
		_selected_number = 0
		_detail_title.text = "Gate %s · Free" % gate
		_detail_times.text = "No flight assigned."
		_detail_reason.text = ""
		_follow_button.disabled = true
		return
	_selected_number = visit.number
	_detail_title.text = "Gate %s · %s" % [gate, visit.callsign]
	var planned: String = FlightWords.clock(visit.due_out)
	# once it is pushed back, nobody knows any more when it docked, so the reason was noted then
	var is_pushed: bool = visit.phase > Visit.Phase.PARKED
	var expected_ms: int = visit.pushed_at if is_pushed else maxi(visit.ready_at, _sim_now)
	var expected: String = FlightWords.clock(expected_ms)
	if visit.phase < Visit.Phase.PARKED:
		_detail_times.text = "Due in %s · Due out %s" % [FlightWords.clock(visit.due_in), planned]
		_detail_reason.text = "Expected arrival." if visit.phase == Visit.Phase.EXPECTED else "On approach to %s." % visit.runway
	else:
		var crit_word: String = " · Slowest: %s" % visit.critical if visit.critical != "" and _is_late(visit) else ""
		_detail_times.text = "Planned %s · %s %s%s" % [planned, "Left" if is_pushed else "Expected", expected, crit_word]
		var least: float = _ops.times[visit.type_id].gate_time_least
		var reason: String = visit.cause if is_pushed else _ops.services.cause(visit, expected_ms, least)
		_detail_reason.text = FlightWords.delay_sentence(reason)
	var followable: bool = _has_state.is_valid() and bool(_has_state.call(visit.number))
	_follow_button.disabled = not followable
