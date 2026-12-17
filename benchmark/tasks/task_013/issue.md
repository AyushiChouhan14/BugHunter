I hit a failure around first n.

The test reported:
assert ops.first_n([1, 2, 3, 4], 2) == [1, 2], "first 2 items"
AssertionError: first 2 items
assert [1] == [1, 2]

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
