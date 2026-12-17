I hit a failure around pad.

The test reported:
assert ops.pad("ab") == "ab00", "default width is 4"
AssertionError: default width is 4
assert 'ab000' == 'ab00'

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
