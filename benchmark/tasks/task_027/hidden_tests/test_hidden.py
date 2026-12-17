from samplelib import ops


def test_repeat():
    assert ops.repeat("ab") == "abab", "default times is 2"
    assert ops.repeat("a", 3) == "aaa"
