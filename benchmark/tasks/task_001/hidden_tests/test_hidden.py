from samplelib import ops


def test_is_positive():
    assert ops.is_positive(1) is True, "1 should be positive"
    assert ops.is_positive(0) is False
    assert ops.is_positive(-3) is False
