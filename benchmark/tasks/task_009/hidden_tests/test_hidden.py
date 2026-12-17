from samplelib import ops


def test_values_differ():
    assert ops.values_differ(1, 2) is True
    assert ops.values_differ(1, 1) is False, "same values do not differ"
