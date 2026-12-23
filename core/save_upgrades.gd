class_name SaveUpgrades
extends RefCounted
## Turns old saved games into the current format, one version at a time.
##
## When Sim.SAVE_VERSION goes up, add a step here and keep an old save under tests/saves so the
## tests keep opening it.


static func to_current(state: Dictionary, version: int) -> Dictionary:
	assert(version >= 1 and version <= Sim.SAVE_VERSION)
	return state
