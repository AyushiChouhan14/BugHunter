from samplelib import ops


def test_greet():
    assert ops.greet("Ada") == "Ada", "default is not excited"
    assert ops.greet("Ada", excited=True) == "Ada!"
