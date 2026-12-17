I hit a failure around parse positive.

The test reported:
assert ops.parse_positive(2) == 2
raise ValueError("negative")
ValueError: negative

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
