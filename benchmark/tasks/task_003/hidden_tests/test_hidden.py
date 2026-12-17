from samplelib import ops


def test_is_adult():
    assert ops.is_adult(18) is True, "18 is an adult"
    assert ops.is_adult(17) is False, "17 is not an adult"
