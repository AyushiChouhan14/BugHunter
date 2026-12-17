from samplelib import ops


def test_has_items():
    assert ops.has_items([1]) is True
    assert ops.has_items([]) is False, "empty has no items"
