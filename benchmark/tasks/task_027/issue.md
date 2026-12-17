I hit a failure around repeat.

The test reported:
assert ops.repeat("ab") == "abab", "default times is 2"
AssertionError: default times is 2
assert 'ababab' == 'abab'

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
