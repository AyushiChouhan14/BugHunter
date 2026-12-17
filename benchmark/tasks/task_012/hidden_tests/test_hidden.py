from samplelib import ops


def test_is_boiling():
    assert ops.is_boiling(100) is True, "100 is boiling"
    assert ops.is_boiling(99) is False
