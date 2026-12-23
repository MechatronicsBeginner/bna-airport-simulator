class_name LandingCard
extends PanelContainer
## What the landing was like, in the numbers a crew would talk about.

signal replay_asked()

## Words for the sink rate at touchdown, up to so many metres per second. The gear is built for 3.05 m/s, 600 feet a minute.
const VERDICTS: Array[Array] = [[0.6, "Very smooth"], [1.2, "Smooth"], [2.3, "Firm"], [3.05, "Hard"], [INF, "Too hard for the gear"]]
const GEAR_LIMIT: float = 3.05
## The painted touchdown zone in metres past the threshold: 500 to 3,000 feet.
const ZONE: Vector2 = Vector2(152.0, 914.0)

var _verdict: Label
var _rows: Dictionary[String, Label] = {}
var _damage: Label


func _init(k: float) -> void:
	name = "LandingCard"
	custom_minimum_size.x = 290.0 * k
	var rows: VBoxContainer = VBoxContainer.new()
	rows.add_theme_constant_override("separation", roundi(5.0 * k))
	add_child(rows)
	rows.add_child(UiStyle.label("Touchdown", k, UiStyle.SMALL_SIZE, UiStyle.QUIET))
	_verdict = UiStyle.label("", k, UiStyle.LARGE_SIZE)
	rows.add_child(_verdict)
	for title: String in ["Sink rate", "Speed over ground", "Past the threshold", "Off the centreline", "Nose wheel down", "Highest load", "Bounces", "To 30 knots"]:
		var row: HBoxContainer = HBoxContainer.new()
		rows.add_child(row)
		var name_label: Label = UiStyle.label(title, k, UiStyle.TEXT_SIZE, UiStyle.QUIET)
		name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(name_label)
		var value: Label = UiStyle.label("", k)
		row.add_child(value)
		_rows[title] = value
	_damage = UiStyle.label("", k, UiStyle.TEXT_SIZE, UiStyle.BAD)
	_damage.visible = false
	rows.add_child(_damage)
	var again: Button = UiStyle.button("Replay", k)
	again.pressed.connect(replay_asked.emit)
	rows.add_child(again)


## The notes of a landing, with names and units as in flight/landing_report.gd.
func show_notes(notes: Dictionary) -> void:
	var sink: float = notes["sink"]
	for verdict: Array in VERDICTS:
		if sink < float(verdict[0]):
			_verdict.text = verdict[1]
			break
	_verdict.add_theme_color_override("font_color", UiStyle.BAD if sink >= GEAR_LIMIT else UiStyle.INK)
	_rows["Sink rate"].text = "%d ft/min" % Units.feet_per_minute(sink)
	_rows["Speed over ground"].text = "%d kt" % Units.knots(notes["ground_speed"] as float)
	var place: float = notes["place"]
	_rows["Past the threshold"].text = "%s ft" % Units.grouped(Units.feet(place))
	_rows["Past the threshold"].add_theme_color_override("font_color", UiStyle.INK if place > ZONE.x and place < ZONE.y else UiStyle.BAD)
	var off: int = Units.feet(notes["off_centre"] as float)
	_rows["Off the centreline"].text = "0 ft" if off == 0 else "%d ft %s" % [absi(off), "right" if off > 0 else "left"]
	var nose_time: float = notes["nose_time"]
	_rows["Nose wheel down"].text = "still up" if nose_time < 0.0 else "after %.1f s" % nose_time
	_rows["Highest load"].text = "%.2f g" % (notes["hardest"] as float)
	var bounces: int = notes["bounces"]
	_rows["Bounces"].text = "none" if bounces == 0 else "%d, up to %.1f ft" % [bounces, (notes["highest_bounce"] as float) / Units.FOOT]
	var slowed: bool = (notes["end_speed"] as float) <= 30.5 * Units.KNOT
	_rows["To 30 knots"].text = "%s ft" % Units.grouped(Units.feet(notes["distance"] as float)) if slowed else "still rolling"
	var damage: PackedStringArray = []
	if notes["tail_strike"]:
		damage.append("The tail struck the runway.")
	if notes["pod_strike"]:
		damage.append("An engine struck the runway.")
	_damage.text = "\n".join(damage)
	_damage.visible = not damage.is_empty()
