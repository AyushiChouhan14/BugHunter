from widget import first_n


def test_first_two():
    assert first_n([1, 2, 3, 4], 2) == [1, 2]
