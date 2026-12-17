from samplelib import ops


def test_at_least():
    assert ops.at_least(5, 5) is True
    assert ops.at_least(4, 5) is False, "4 is not at least 5"
