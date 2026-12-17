from samplelib import ops


def test_is_freezing():
    assert ops.is_freezing(0) is True, "0 is freezing"
    assert ops.is_freezing(1) is False
