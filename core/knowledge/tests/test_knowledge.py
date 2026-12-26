import fource.knowledge


def test_public_api_is_declared() -> None:
    assert isinstance(fource.knowledge.__all__, list)
