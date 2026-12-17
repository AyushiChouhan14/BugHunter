import pytest

from samplelib import ops


def test_parse_positive():
    assert ops.parse_positive(2) == 2
    with pytest.raises(ValueError):
        ops.parse_positive(-1)
