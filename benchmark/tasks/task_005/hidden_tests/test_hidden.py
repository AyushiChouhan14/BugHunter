from samplelib import ops


def test_is_senior():
    assert ops.is_senior(65) is True, "65 is a senior"
    assert ops.is_senior(64) is False
