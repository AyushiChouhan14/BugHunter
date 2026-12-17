import pytest

from samplelib import ops


def test_require_key():
    assert ops.require_key({"a": 1}, "a") == 1
    with pytest.raises(KeyError):
        ops.require_key({}, "a")
