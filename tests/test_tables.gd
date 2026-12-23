extends TestCase
## The table loader must catch wrong units, bad numbers and values out of range.


func _load(content: String) -> Array:
	var path: String = OS.get_cache_dir().path_join("bna_table_%d.tsv" % OS.get_process_id())
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(content)
	file.close()
	var errors: PackedStringArray = []
	var columns: Array[Tables.Column] = [Tables.text("name"), Tables.number("span", "m", 5.0, 90.0), Tables.whole("seats", "", 1, 900)]
	var rows: Array[Dictionary] = Tables.load_table(path, columns, errors)
	DirAccess.remove_absolute(path)
	return [rows, errors]


func test_a_good_table_loads() -> void:
	var result: Array = _load("# note\nname\tspan [m]\tseats\n737-800\t34.32\t175\n")
	equal(result[1], PackedStringArray(), "errors")
	equal(result[0][0], {"name": "737-800", "span": 34.32, "seats": 175}, "row")


func test_bad_tables_are_reported() -> void:
	check(_load("name\tspan [ft]\tseats\nx\t100\t5\n")[1].size() == 1, "a wrong unit passed")
	check(_load("name\tspan [m]\tseats\nx\twide\t5\n")[1].size() == 1, "a word passed as a number")
	check(_load("name\tspan [m]\tseats\nx\t340\t5\n")[1].size() == 1, "a value out of range passed")
	check(_load("")[1].size() == 1, "an empty file passed")
