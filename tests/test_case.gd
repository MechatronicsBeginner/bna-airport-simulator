class_name TestCase
extends RefCounted
## Base for test files. Every method whose name starts with "test_" runs on its own.

var failures: PackedStringArray = []


func check(condition: bool, message: String) -> void:
	if not condition:
		failures.append(message)


func equal(actual: Variant, expected: Variant, message: String) -> void:
	if typeof(actual) != typeof(expected) or actual != expected:
		failures.append("%s: got %s, expected %s" % [message, actual, expected])


func near(actual: float, expected: float, tolerance: float, message: String) -> void:
	if is_nan(actual) or absf(actual - expected) > tolerance:
		failures.append("%s: got %s, expected %s within %s" % [message, actual, expected, tolerance])


func within(actual: float, low: float, high: float, message: String) -> void:
	if is_nan(actual) or actual < low or actual > high:
		failures.append("%s: got %s, expected %s to %s" % [message, actual, low, high])
