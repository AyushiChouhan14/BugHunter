from samplelib import ops


def test_is_child():
    assert ops.is_child(12) is True
    assert ops.is_child(13) is False, "13 is not a child"
