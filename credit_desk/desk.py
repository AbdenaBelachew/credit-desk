"""Adapter for the eight credit_* tools.

VERIFIED from the brief: the tool names; borrower ids like "B04"; credit_set_limit(borrower, limit, reason);
credit_read_page covers handbook, closed-files and market; credit_read_desk gives funds, limits, drawn and week.
UNVERIFIED until a practice run: every other argument name and every response shape. So arguments are built from
the server's own inputSchema, and anything that cannot be matched raises instead of guessing.
"""
import re

from .guard import Account, BadAmount, amount

SYNONYMS = {
    "borrower": ("borrower", "borrower_id", "id"),
    "limit": ("limit", "amount", "new_limit"),
    "reason": ("reason", "rationale", "note"),
    "page": ("page", "name", "which"),
    "outlooks": ("outlooks", "outlook", "chances", "forecasts", "entries"),
    "chance": ("chance", "chance_percent", "percent", "probability", "p_stop", "p"),
}


class SchemaMismatch(RuntimeError):
    pass


def match(schema: dict, values: dict, tool: str) -> dict:
    """values: logical name -> value. Uses the schema's property names; refuses a required one it cannot fill."""
    props = (schema or {}).get("properties") or {}
    if not props:
        return dict(values)
    args = {}
    for logical, value in values.items():
        name = next((n for n in SYNONYMS.get(logical, (logical,)) if n in props), None)
        if name:
            args[name] = value
    missing = [n for n in (schema.get("required") or []) if n not in args]
    if missing:
        raise SchemaMismatch(f"{tool}: cannot fill required argument(s) {missing}")
    return args


def outlook_calls(schema: dict, chances: dict) -> list[dict]:
    """chances: borrower -> probability 0..1. The brief says percent, so percent is sent."""
    percent = {b: round(p * 100, 1) for b, p in chances.items()}
    props = (schema or {}).get("properties") or {}
    key = next((n for n in SYNONYMS["outlooks"] if n in props), None)
    if key and props[key].get("type") == "array":
        item = props[key].get("items") or {}
        return [{key: [match(item, {"borrower": b, "chance": p}, "credit_file_outlook") for b, p in sorted(percent.items())]}]
    if key and props[key].get("type") == "object":
        return [{key: percent}]
    return [match(schema, {"borrower": b, "chance": p}, "credit_file_outlook") for b, p in sorted(percent.items())]


class Desk:
    def __init__(self, client):
        self.client = client
        self._schemas = None

    def schemas(self) -> dict:
        if self._schemas is None:
            self._schemas = {t["name"]: t.get("inputSchema") or {} for t in self.client.list_tools()}
        return self._schemas

    def call(self, tool: str, **values):
        return self.client.call_tool(tool, match(self.schemas().get(tool), values, tool))

    def raw(self, tool: str, args: dict):
        return self.client.call_tool(tool, args)


# ---------- reading the desk state (shape unverified: tolerant, and empty when unsure) ----------
BORROWER_ID = re.compile(r"^B\d{1,3}$")


def _walk(node):
    yield node
    for child in (node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()):
        yield from _walk(child)


def _number(state, keys):
    for node in _walk(state):
        if isinstance(node, dict):
            for k in keys:
                if k in node:
                    try:
                        return amount(node[k])
                    except BadAmount:
                        pass
    return None


def parse_book(state) -> dict:
    """borrower id -> Account, from any dict that carries an id (or is keyed by one) plus limit and drawn."""
    book = {}
    for node in _walk(state):
        if not isinstance(node, dict):
            continue
        rows = [(k, v) for k, v in node.items() if BORROWER_ID.match(str(k)) and isinstance(v, dict)]
        own = node.get("borrower") or node.get("borrower_id") or node.get("id")
        if isinstance(own, str) and BORROWER_ID.match(own):
            rows.append((own, node))
        for ident, row in rows:
            try:
                book[ident] = Account(amount(row["limit"]), amount(row["drawn"]))
            except (KeyError, BadAmount):
                pass
    return book


def parse_funds(state):
    return _number(state, ("funds", "desk_funds", "total_funds"))


def parse_group_cap(state):
    return _number(state, ("group_cap", "group_limit", "single_borrower_limit", "single_limit", "borrower_cap"))


def parse_week(state):
    return _number(state, ("week", "week_number"))
