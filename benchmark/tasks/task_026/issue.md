I hit a failure around require key.

The test reported:
assert ops.require_key({"a": 1}, "a") == 1
raise KeyError(key)
KeyError: 'a'

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
