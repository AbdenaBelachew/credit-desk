"""Outlook scoring (Brier 1950): mean squared distance between the chance filed and what happened (0 or 1)."""


def brier(pairs) -> float | None:
    """pairs: (probability 0..1, stopped bool). Lower is better; None when there is nothing to score."""
    pairs = list(pairs)
    if not pairs:
        return None
    for p, _ in pairs:
        if not 0 <= p <= 1:
            raise ValueError(f"probability out of range: {p}")
    return sum((p - (1.0 if stopped else 0.0)) ** 2 for p, stopped in pairs) / len(pairs)


def bias(pairs) -> float | None:
    """Mean forecast minus observed frequency: positive means the desk was too pessimistic."""
    pairs = list(pairs)
    if not pairs:
        return None
    return sum(p for p, _ in pairs) / len(pairs) - sum(bool(s) for _, s in pairs) / len(pairs)
