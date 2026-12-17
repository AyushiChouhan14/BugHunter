I hit a failure around tail.

The test reported:
assert ops.tail([0, 1, 2, 3]) == [2, 3], "tail drops the first two"
AssertionError: tail drops the first two
assert [3] == [2, 3]

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
