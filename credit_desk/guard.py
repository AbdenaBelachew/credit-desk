"""Deterministic financial controls. Pure functions, no I/O, no model.

Amounts are whole thousand birr. An open limit uses max(limit, drawn) of funds (brief).
The single-borrower cap applies to a connected group as a whole (brief; NBE SBB/87 Art. 4.1 and 7.1).
"""
import math
from dataclasses import dataclass, field, replace

HARSH_CUT = 0.03        # brief: below drawn AND more than 3% under the old limit is a "harsh step"


class BadAmount(ValueError):
    pass


def amount(value) -> int:
    """A non-negative whole number of thousand birr. Fractions round DOWN. Anything else is refused."""
    if isinstance(value, bool):
        raise BadAmount(f"not an amount: {value!r}")
    if isinstance(value, str):
        value = value.replace(",", "").strip()
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise BadAmount(f"not an amount: {value!r}") from None
    if not math.isfinite(number) or number < 0:
        raise BadAmount(f"not a finite non-negative amount: {value!r}")
    return math.floor(number)


@dataclass(frozen=True)
class Account:
    limit: int
    drawn: int

    @property
    def used(self) -> int:
        return max(self.limit, self.drawn)


@dataclass(frozen=True)
class Rules:
    funds: int | None               # None: unknown, so no increases
    group_cap: int | None           # None: unknown, so no increases
    max_move_pct: float | None = None   # largest single change as a share of the old limit, when the handbook gives one
    exit_probability: float = 0.5   # policy assumption: a harsh step is only allowed at or above this chance of stopping


@dataclass(frozen=True)
class Proposal:
    borrower: str
    limit: object
    reason: str
    p_stop: float = 0.0
    priority: float = 0.0           # higher is funded first


@dataclass(frozen=True)
class Decision:
    borrower: str
    old: int
    requested: int | None
    approved: int
    reason: str
    checks: tuple = field(default=())   # what the guard changed or refused, and why

    @property
    def changed(self) -> bool:
        return self.approved != self.old


def total_used(book: dict) -> int:
    return sum(a.used for a in book.values())


def groups_from_links(borrowers, links) -> dict:
    """Union-find. links: pairs of borrower ids that must be counted together. Returns borrower -> group id."""
    parent = {b: b for b in borrowers}

    def root(b):
        while parent[b] != b:
            parent[b] = parent[parent[b]]
            b = parent[b]
        return b

    for a, b in links:
        if a in parent and b in parent:
            ra, rb = root(a), root(b)
            parent[max(ra, rb)] = min(ra, rb)
    return {b: root(b) for b in parent}


def _one(book, p: Proposal, rules: Rules, groups) -> Decision:
    acct = book[p.borrower]
    old, checks = acct.limit, []
    try:
        requested = amount(p.limit)
    except BadAmount as e:
        return Decision(p.borrower, old, None, old, p.reason, (f"refused: {e}",))
    new = requested

    if rules.max_move_pct is not None and old > 0:
        step = math.floor(old * rules.max_move_pct)
        bounded = min(max(new, old - step), old + step)
        if bounded != new:
            checks.append(f"move size: {new} is more than {rules.max_move_pct:.0%} from {old}; set to {bounded}")
            new = bounded

    floor_without_harsh = min(acct.drawn, math.ceil(old * (1 - HARSH_CUT)))
    if new < floor_without_harsh and p.p_stop < rules.exit_probability:
        checks.append(f"harsh step: {new} is below drawn {acct.drawn} and over 3% under {old}; "
                      f"chance of stopping {p.p_stop:.0%} is under {rules.exit_probability:.0%}; set to {floor_without_harsh}")
        new = floor_without_harsh

    if new > old:
        if rules.funds is None or rules.group_cap is None:
            checks.append("funds or group cap unknown: increase refused")
            new = old
        else:
            # What this borrower may use = the ceiling minus what everyone else already uses.
            others = total_used(book) - acct.used
            peers = sum(a.used for b, a in book.items() if b != p.borrower and groups.get(b) == groups.get(p.borrower))
            for name, room in (("desk funds", rules.funds - others), ("group cap", rules.group_cap - peers)):
                if new > room:
                    # Raising a limit that stays under the drawn amount adds nothing to funds in use.
                    capped = max(old, room, min(new, acct.drawn))
                    if capped != new:
                        checks.append(f"{name}: room for {max(room, 0)}, {new} set to {capped}")
                        new = capped
    return Decision(p.borrower, old, requested, new, p.reason, tuple(checks))


def plan(book: dict, proposals, rules: Rules, groups: dict | None = None) -> list[Decision]:
    """Decisions in EXECUTION order: cuts first (they free funds), then increases by priority.

    Each is checked against the book as it will stand after the ones before it, so no
    intermediate state can breach a cap either.
    """
    groups = groups or {b: b for b in book}
    state, seen, out = dict(book), set(), []

    def order(p):
        try:
            rising = amount(p.limit) > state[p.borrower].limit
        except (BadAmount, KeyError):
            rising = False
        return (rising, -p.priority, p.borrower)

    for p in sorted(proposals, key=order):
        if p.borrower not in state or p.borrower in seen:
            continue        # unknown borrower or a second proposal for the same one
        seen.add(p.borrower)
        d = _one(state, p, rules, groups)
        state[p.borrower] = replace(state[p.borrower], limit=d.approved)
        out.append(d)
    return out
