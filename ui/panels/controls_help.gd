class_name ControlsHelp
extends PanelContainer
## Every gesture and key in one list. Nothing in the game needs a mouse.

const LINES: Array[Array] = [
	["Two fingers up or down", "zoom"], ["Two fingers left or right", "turn"], ["Click and drag", "look around, or move across the airport"],
	["Click an aircraft, or Tab", "select it"], ["1 to 6", "change camera"], ["W A S D and arrow keys", "move and look around"],
	["Space", "pause"], ["N", "follow the next landing"], ["L", "list of all flights"], ["G", "gate chart"],
	["R", "replay the last touchdown"], ["M", "sound on or off"],
	["H", "show or hide this list"], ["F11", "full screen"],
	["T", "test: switch parts of the picture off, one by one"],
]


func _init(k: float) -> void:
	name = "ControlsHelp"
	var rows: GridContainer = GridContainer.new()
	rows.columns = 2
	rows.add_theme_constant_override("h_separation", roundi(18.0 * k))
	add_child(rows)
	for line: Array in LINES:
		rows.add_child(UiStyle.label(line[0] as String, k))
		rows.add_child(UiStyle.label(line[1] as String, k, UiStyle.TEXT_SIZE, UiStyle.QUIET))
