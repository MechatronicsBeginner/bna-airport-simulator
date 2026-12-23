extends Control
## The first screen. It grows into the main menu; until then it says what this build is.


func _ready() -> void:
	var label := Label.new()
	label.text = "BNA Airport Simulator %s\nDevelopment version" % ProjectSettings.get_setting("application/config/version")
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	add_child(label)
