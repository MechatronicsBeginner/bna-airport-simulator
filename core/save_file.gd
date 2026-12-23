class_name SaveFile
extends RefCounted
## Saved games on disk: a short header, then the compressed state.
##
## The state is stored in the engine's binary form, which keeps 64-bit whole numbers and decimals
## exact. Text formats would round them, and a reloaded game would slowly drift apart.

const MAGIC: int = 0x53414E42  # "BNAS"
const KEEP: int = 5


static func write(path: String, state: Dictionary) -> Error:
	var raw: PackedByteArray = var_to_bytes(state)
	var temporary: String = path + ".tmp"
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return FileAccess.get_open_error()
	file.store_32(MAGIC)
	file.store_32(state["version"])
	file.store_64(raw.size())
	file.store_buffer(raw.compress(FileAccess.COMPRESSION_ZSTD))
	file.close()
	# Renaming last means a crash while writing never damages the previous save.
	return DirAccess.rename_absolute(temporary, path)


## Returns an empty dictionary when the file is missing, damaged or from a newer version.
static func read(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() < 16 or file.get_32() != MAGIC:
		return {}
	var version: int = file.get_32()
	var raw_size: int = file.get_64()
	if version > Sim.SAVE_VERSION or raw_size <= 0 or raw_size > 1 << 30:
		return {}
	var raw: PackedByteArray = file.get_buffer(file.get_length() - 16).decompress(raw_size, FileAccess.COMPRESSION_ZSTD)
	if raw.size() != raw_size:
		return {}
	var state: Variant = bytes_to_var(raw)
	return SaveUpgrades.to_current(state as Dictionary, version) if state is Dictionary else {}


## Deletes all but the newest saves in a folder.
static func prune(folder: String) -> void:
	var names: PackedStringArray = []
	for name: String in DirAccess.get_files_at(folder):
		if name.ends_with(".bnasave"):
			names.append(name)
	names.sort()
	for i: int in range(names.size() - KEEP):
		DirAccess.remove_absolute(folder.path_join(names[i]))
