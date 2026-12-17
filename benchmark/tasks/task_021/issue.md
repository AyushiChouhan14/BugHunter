I hit a failure around safe div.

The test reported:
assert ops.safe_div(1, 0) is None, "divide by zero returns None"
ZeroDivisionError: division by zero

Please fix the implementation. I did not change the tests, and I do not know which line is wrong.
