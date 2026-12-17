from samplelib import ops


def test_pad():
    assert ops.pad("ab") == "ab00", "default width is 4"
    assert ops.pad("abcd") == "abcd"
    assert ops.pad("abcde") == "abcde"
