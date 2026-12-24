class_name GroundPhoto
## Hands the aerial photos to a material whose shader includes ground_photo.gdshaderinc.


static func dress(material: ShaderMaterial) -> void:
	for sheet: String in ["near", "mid", "far"]:
		material.set_shader_parameter("photo_" + sheet, load("res://assets/ground/photo_%s.jpg" % sheet))
	material.set_shader_parameter("puddle_map", load("res://assets/ground/puddles.png"))
