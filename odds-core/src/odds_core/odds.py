import math

# Smallest positive float: reported instead of 0 when the arrival is reachable but 0.9**k underflows.
SMALLEST_ODDS = 5e-324
SIGNIFICANT_DIGITS = 4


def compute_odds(k: int | None) -> int | float:
    """Probability of success in percent, `100 * 0.9**k`, with the one rounding rule (plan L3a).

    `k` is the minimal number of bounty hunter encounters (from `get_encounters`), or
    `None` when the arrival cannot be reached in time. Returns:
    - `0` only when unreachable;
    - an `int` for whole values (100, 90, 81), after removing floating point noise;
    - otherwise a `float` with 4 significant digits (72.9, 65.61, 0.004498);
    - never 0 when reachable: `5e-324` once the value underflows (k >= 7073).
    """
    if k is None:
        return 0
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        raise ValueError(f"k must be a non-negative integer or None, got {k!r}")

    value = 100 * 0.9**k
    if value == 0.0:  # underflow
        return SMALLEST_ODDS
    rounded = round(value, SIGNIFICANT_DIGITS - 1 - math.floor(math.log10(value)))
    if rounded == 0.0:
        return SMALLEST_ODDS
    if rounded == int(rounded):
        return int(rounded)
    return rounded
