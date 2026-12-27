class_name CrewPanel
extends PanelContainer
## Sizes the shared ramp crews and shows today's departure delays by cause. Money comes in a later version, so no prices appear.

signal changed()

const EVERY: float = 0.5
const NAME_WIDTH: float = 150.0
const COUNT_WIDTH: float = 136.0
const CAUSE_WIDTH: float = 140.0
const DETAIL_WIDTH: float = 180.0
const MIN_WIDTH: float = 420.0
const MIN_POOL_SIZE: int = 1
const HOURS: int = SimTime.DAY / SimTime.HOUR


class PoolRow:
	extends RefCounted
	var pool_id: String
	var count_label: Label
	var minus_button: Button
	var plus_button: Button


var _k: float
var _sim: Sim
var _ops: OpsModule
var _rows: Array[PoolRow] = []
var _message: Label
var _summary: Label
var _causes_box: VBoxContainer
var _wait: float = 0.0


func _init(k: float, sim: Sim, ops: OpsModule) -> void:
	name = "CrewPanel"
	_k = k
	_sim = sim
	_ops = ops
	custom_minimum_size.x = MIN_WIDTH * k

	var root: VBoxContainer = VBoxContainer.new()
	root.add_theme_constant_override("separation", roundi(8.0 * k))
	add_child(root)

	root.add_child(UiStyle.label("Crews and vehicles", k, UiStyle.SMALL_SIZE, UiStyle.QUIET))
	var pool_box: VBoxContainer = VBoxContainer.new()
	pool_box.add_theme_constant_override("separation", roundi(6.0 * k))
	root.add_child(pool_box)

	for pool_id: String in _ops.services.pools:
		var pool: Services.Pool = _ops.services.pools[pool_id]
		var line: HBoxContainer = HBoxContainer.new()
		line.add_theme_constant_override("separation", roundi(8.0 * k))
		pool_box.add_child(line)

		var title: Label = UiStyle.label(pool.name, k)
		title.custom_minimum_size.x = NAME_WIDTH * k
		title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		line.add_child(title)

		var count_label: Label = UiStyle.label("", k, UiStyle.TEXT_SIZE, UiStyle.QUIET)
		count_label.custom_minimum_size.x = COUNT_WIDTH * k
		count_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		count_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(count_label)

		var minus: Button = UiStyle.button("−", k)
		minus.name = "Minus_" + pool_id
		minus.pressed.connect(_resize.bind(pool_id, -1))
		line.add_child(minus)

		var plus: Button = UiStyle.button("+", k)
		plus.name = "Plus_" + pool_id
		plus.pressed.connect(_resize.bind(pool_id, 1))
		line.add_child(plus)

		var row: PoolRow = PoolRow.new()
		row.pool_id = pool_id
		row.count_label = count_label
		row.minus_button = minus
		row.plus_button = plus
		_rows.append(row)

	_message = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.BAD)
	_message.visible = false
	root.add_child(_message)

	var divider: HSeparator = HSeparator.new()
	root.add_child(divider)

	root.add_child(UiStyle.label("Today so far", k, UiStyle.SMALL_SIZE, UiStyle.QUIET))
	_summary = UiStyle.label("", k)
	root.add_child(_summary)

	_causes_box = VBoxContainer.new()
	_causes_box.add_theme_constant_override("separation", roundi(4.0 * k))
	root.add_child(_causes_box)


## Updates busy counts and today's delay summary at most twice a second unless look_again() was called.
func show_crews(delta: float) -> void:
	_wait -= delta
	if _wait > 0.0:
		return
	_wait = EVERY
	_refresh()


## Forces an immediate redraw on the next show_crews() call.
func look_again() -> void:
	_wait = 0.0


## Returns the − button for a pool id, for tests.
func minus_button(pool_id: String) -> Button:
	for row: PoolRow in _rows:
		if row.pool_id == pool_id:
			return row.minus_button
	return null


## Returns the + button for a pool id, for tests.
func plus_button(pool_id: String) -> Button:
	for row: PoolRow in _rows:
		if row.pool_id == pool_id:
			return row.plus_button
	return null


## Returns the busy label text for a pool id, for tests.
func count_text(pool_id: String) -> String:
	for row: PoolRow in _rows:
		if row.pool_id == pool_id:
			return row.count_label.text
	return ""


## Returns the summary text shown under "Today so far", for tests.
func summary_text() -> String:
	return _summary.text


## Returns the current refusal/error message text, for tests.
func message_text() -> String:
	return _message.text


## Returns the displayed cause lines in order (worst first), for tests.
func cause_lines() -> PackedStringArray:
	var out: PackedStringArray = []
	for child: Node in _causes_box.get_children():
		if child is Label:
			out.append((child as Label).text)
		elif child is HBoxContainer:
			var parts: PackedStringArray = []
			for inner: Node in child.get_children():
				if inner is Label:
					parts.append((inner as Label).text)
			out.append(" · ".join(parts))
	return out


func _resize(pool_id: String, step: int) -> void:
	var pool: Services.Pool = _ops.services.pools.get(pool_id)
	if pool == null:
		return
	var next_size: int = pool.size + step
	var refusal: String = _sim.submit(OpsModule.SIZE_POOL, {"pool": pool_id, "size": next_size})
	_message.text = refusal
	_message.visible = refusal != ""
	_refresh()
	if refusal == "":
		changed.emit()


func _refresh() -> void:
	for row: PoolRow in _rows:
		var pool: Services.Pool = _ops.services.pools[row.pool_id]
		var busy: int = _ops.services.busy(row.pool_id, _ops.visits, _sim.now)
		row.count_label.text = "%d of %d at work" % [busy, pool.size]
		row.minus_button.disabled = pool.size <= MIN_POOL_SIZE
		row.plus_button.disabled = pool.size >= pool.most

	for child: Node in _causes_box.get_children():
		_causes_box.remove_child(child)
		child.queue_free()

	var today: int = SimTime.day_of(_sim.now)
	var from: int = (today - 1) * HOURS
	var total_pushes: int = LogBook.total(_ops.book.pushes, from)
	if total_pushes == 0:
		_summary.text = "No flights have left yet today."
		return

	var avg_s: float = _ops.book.average_delay(from)
	var total_late: int = LogBook.total(_ops.book.late, from)
	_summary.text = "%d departed · Average delay %s · %d over 15 min late" % [total_pushes, hours_minutes(avg_s), total_late]

	var causes: Dictionary = _ops.book.causes_on(today)
	if causes.is_empty():
		_causes_box.add_child(UiStyle.label("Everybody left on time", _k, UiStyle.TEXT_SIZE, UiStyle.GOOD))
		return

	var entries: Array[Array] = []
	for cause: String in causes:
		var data: Array = causes[cause]
		entries.append([cause, int(data[0]), int(data[1])])
	entries.sort_custom(func(one: Array, other: Array) -> bool:
		if int(one[2]) != int(other[2]):
			return int(one[2]) > int(other[2])
		if int(one[1]) != int(other[1]):
			return int(one[1]) > int(other[1])
		return String(one[0]) < String(other[0]))

	for entry: Array in entries:
		var line: HBoxContainer = HBoxContainer.new()
		_causes_box.add_child(line)
		var cause_name: String = str(entry[0])
		var flights: int = int(entry[1])
		var delay_s: float = float(entry[2])
		var label_name: Label = UiStyle.label(cause_name.capitalize(), _k)
		label_name.custom_minimum_size.x = CAUSE_WIDTH * _k
		line.add_child(label_name)
		var word: String = "flight" if flights == 1 else "flights"
		var detail: Label = UiStyle.label("%d %s · %s total" % [flights, word, hours_minutes(delay_s)], _k, UiStyle.TEXT_SIZE, UiStyle.QUIET)
		detail.custom_minimum_size.x = DETAIL_WIDTH * _k
		line.add_child(detail)


## Formats seconds as hours and minutes (never raw seconds or milliseconds).
static func hours_minutes(seconds: float) -> String:
	var whole_min: int = maxi(roundi(seconds / 60.0), 0)
	if whole_min == 0:
		return "0 min"
	var hours: int = whole_min / 60
	var minutes: int = whole_min % 60
	if hours == 0:
		return "%d min" % minutes
	return "%d h %02d min" % [hours, minutes]
