class_name PapiView
extends Node3D
## The precision approach path indicators: four light boxes beside each touchdown area, red or white by the eye's angle.

const CASING: Color = Color(0.86, 0.50, 0.04)


## `heights` gives the ground at east and north.
func _init(heights: Callable) -> void:
	name = "Papi"
	var body: SurfaceTool = AidView.start()
	var lenses: SurfaceTool = AidView.start()
	var glares: SurfaceTool = AidView.start()
	for row: Dictionary in AidView.load_aids():
		if str(row["kind"]) != "papi":
			continue
		var heading: float = deg_to_rad(float(row["heading"]))
		var angle: float = float(row["extra"])
		var frame: Transform3D = Transform3D(Basis(Vector3.UP, PI - heading), AidView.ground_place(row, heights))
		AidView.box(body, frame, Vector3(0.0, 0.02, -0.05), Vector3(1.6, 0.12, 1.5), AidView.CONCRETE)
		for x: float in [-0.45, 0.45]:
			for z: float in [-0.4, 0.35]:
				AidView.rod(body, frame, Vector3(x, 0.0, z), Vector3(x, 0.55, z), 0.035, AidView.STEEL)
		AidView.box(body, frame, Vector3(0.0, 0.78, -0.05), Vector3(1.25, 0.46, 1.05), CASING)
		AidView.box(body, frame, Vector3(0.0, 1.03, 0.02), Vector3(1.32, 0.05, 1.22), CASING)
		AidView.box(body, frame, Vector3(0.0, 0.78, 0.49), Vector3(1.16, 0.36, 0.03), AidView.DARK)
		for x: float in [-0.36, 0.0, 0.36]:
			var corners: Array[Vector3] = [
				frame * Vector3(x - 0.13, 0.87, 0.51), frame * Vector3(x + 0.13, 0.87, 0.51),
				frame * Vector3(x + 0.13, 0.69, 0.51), frame * Vector3(x - 0.13, 0.69, 0.51),
			]
			lenses.set_uv2(Vector2(angle, heading))
			AidView.quad(lenses, corners, Color.WHITE)
		AidView.glare(glares, frame * Vector3(0.0, 0.78, 0.55), angle, heading)
	add_child(AidView.drawing(body, AidView.paint()))
	add_child(AidView.drawing(lenses, AidView.lamp_material("res://world/airfield/lamp_lens.gdshader")))
	add_child(AidView.drawing(glares, AidView.lamp_material("res://world/airfield/lamp_glare.gdshader")))
