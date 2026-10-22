import pytest

from odds_core import compute_odds


@pytest.mark.parametrize(
    ("k", "expected"),
    [(None, 0), (0, 100), (1, 90), (2, 81), (3, 72.9), (4, 65.61), (95, 0.004498), (7500, 5e-324)],
)
def test_rounding(k: int | None, expected: float) -> None:
    assert compute_odds(k) == expected


def test_whole_values_are_ints() -> None:
    assert type(compute_odds(1)) is int
    assert type(compute_odds(3)) is float


def test_never_zero_when_reachable() -> None:
    assert compute_odds(10**6) == 5e-324


@pytest.mark.parametrize("k", [-1, True, 1.0, "1"])
def test_rejects_invalid_k(k: object) -> None:
    with pytest.raises(ValueError, match="non-negative integer"):
        compute_odds(k)  # type: ignore[arg-type]
