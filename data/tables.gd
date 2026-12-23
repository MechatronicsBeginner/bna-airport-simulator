class_name Tables
extends RefCounted
## Loads the number tables under data/ and checks them.
##
## A table is a tab-separated text file. Its first line names each column with its unit in
## brackets, such as "wing_area [m2]". Lines that start with # are notes. The caller lists the
## columns it expects, so a wrong unit, a missing number or a value out of range stops the game
## at start instead of quietly changing how aircraft fly.


class Column:
	var name: String
	var unit: String
	var type: int
	var low: float
	var high: float

	func _init(p_name: String, p_unit: String, p_type: int, p_low: float, p_high: float) -> void:
		name = p_name
		unit = p_unit
		type = p_type
		low = p_low
		high = p_high

	func header() -> String:
		return name if unit == "" else "%s [%s]" % [name, unit]


static func text(name: String) -> Column:
	return Column.new(name, "", TYPE_STRING, 0.0, 0.0)


static func number(name: String, unit: String, low: float, high: float) -> Column:
	return Column.new(name, unit, TYPE_FLOAT, low, high)


static func whole(name: String, unit: String, low: int, high: int) -> Column:
	return Column.new(name, unit, TYPE_INT, low, high)


## Reads a table. Problems go into the errors list, one readable sentence each.
static func load_table(path: String, columns: Array[Column], errors: PackedStringArray) -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	var content: String = FileAccess.get_file_as_string(path)
	if content == "":
		errors.append("%s is missing or empty" % path)
		return rows
	var place: Dictionary[String, int] = {}
	var line_number: int = 0
	for line: String in content.split("\n"):
		line_number += 1
		line = line.trim_suffix("\r")
		if line.strip_edges() == "" or line.begins_with("#"):
			continue
		var cells: PackedStringArray = line.split("\t")
		if place.is_empty():
			for i: int in cells.size():
				place[cells[i].strip_edges()] = i
			for column: Column in columns:
				if not place.has(column.header()):
					errors.append("%s has no column \"%s\"" % [path, column.header()])
			if not errors.is_empty():
				return rows
			continue
		var row: Dictionary = {}
		for column: Column in columns:
			var i: int = place[column.header()]
			var cell: String = cells[i].strip_edges() if i < cells.size() else ""
			row[column.name] = _value(column, cell, "%s line %d" % [path, line_number], errors)
		rows.append(row)
	return rows


static func _value(column: Column, cell: String, where: String, errors: PackedStringArray) -> Variant:
	if column.type == TYPE_STRING:
		return cell
	var valid: bool = cell.is_valid_int() if column.type == TYPE_INT else cell.is_valid_float()
	if not valid:
		errors.append("%s: %s is \"%s\", not a number" % [where, column.name, cell])
		return 0 if column.type == TYPE_INT else 0.0
	var value: float = cell.to_float()
	if value < column.low or value > column.high:
		errors.append("%s: %s is %s, outside %s to %s" % [where, column.name, cell, column.low, column.high])
	if column.type == TYPE_INT:
		return cell.to_int()
	return value
