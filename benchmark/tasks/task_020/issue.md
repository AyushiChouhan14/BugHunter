I hit a failure around count from.

The test reported:
assert ops.count_from(1, 4) == [1, 2, 3], "range stop is exclusive"
AssertionError: range stop is exclusive
assert [1, 2] == [1, 2, 3]

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
