from samplelib import ops


def test_at_most():
    assert ops.at_most(5, 5) is True
    assert ops.at_most(6, 5) is False, "6 is not at most 5"
