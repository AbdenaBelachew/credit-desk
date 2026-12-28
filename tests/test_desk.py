"""LOCAL SIMULATION ONLY. FakeDesk invents response shapes; passing says nothing about real Sim Hours."""
import copy
import unittest

from credit_desk.analyst import ModelError
from credit_desk.desk import SchemaMismatch, match, outlook_calls, parse_book
from credit_desk.guard import Account, Proposal, Rules, amount, groups_from_links, plan, total_used
from credit_desk.mcp import TransportError
from credit_desk.operator import Operator
from credit_desk.relay import Relay
from credit_desk.score import bias, brier
from credit_desk.store import Store

KEBENA = Account(6000, 5200)


def one(book, borrower, limit, rules=Rules(funds=100000, group_cap=50000), groups=None, **kw):
    return plan(book, [Proposal(borrower, limit, "r", **kw)], rules, groups)[0]


class GuardTest(unittest.TestCase):
    def test_worked_example(self):
        self.assertEqual(KEBENA.used, 6000)
        self.assertEqual(Account(5400, 5200).used, 5400)
        self.assertEqual(Account(5100, 5200).used, 5200)

    def test_harsh_step_needs_high_risk(self):
        d = one({"B04": KEBENA}, "B04", 5100)
        self.assertEqual(d.approved, 5200)
        self.assertTrue(d.checks)
        self.assertEqual(one({"B04": KEBENA}, "B04", 5100, p_stop=0.8).approved, 5100)

    def test_cut_above_drawn_is_allowed(self):
        self.assertEqual(one({"B04": KEBENA}, "B04", 5400).checks, ())

    def test_funds_cap(self):
        book = {"B01": Account(4000, 0), "B02": Account(4000, 0)}
        self.assertEqual(one(book, "B01", 9000, Rules(10000, 50000)).approved, 6000)

    def test_group_cap_counts_connected_borrowers_together(self):
        book = {"B01": Account(4000, 0), "B02": Account(4000, 0)}
        groups = groups_from_links(book, [("B01", "B02")])
        self.assertEqual(one(book, "B01", 9000, Rules(100000, 10000), groups).approved, 6000)

    def test_cuts_run_first_and_fund_increases_by_priority(self):
        book = {"B01": Account(5000, 0), "B02": Account(5000, 0), "B03": Account(0, 0)}
        out = plan(book, [Proposal("B02", 9000, "r", priority=0.1), Proposal("B03", 3000, "r", priority=0.9),
                          Proposal("B01", 1000, "r")], Rules(10000, 50000))
        self.assertEqual([(d.borrower, d.approved) for d in out], [("B01", 1000), ("B03", 3000), ("B02", 6000)])

    def test_no_intermediate_state_breaches_funds(self):
        book = {f"B{i:02}": Account(1000, 500) for i in range(1, 11)}
        for d in plan(book, [Proposal(b, 99999, "r") for b in book], Rules(12000, 50000)):
            book[d.borrower] = Account(d.approved, book[d.borrower].drawn)
            self.assertLessEqual(total_used(book), 12000)

    def test_unknown_funds_or_cap_blocks_increases_only(self):
        self.assertEqual(one({"B04": KEBENA}, "B04", 7000, Rules(None, 50000)).approved, 6000)
        self.assertEqual(one({"B04": KEBENA}, "B04", 7000, Rules(100000, None)).approved, 6000)
        self.assertEqual(one({"B04": KEBENA}, "B04", 5500, Rules(None, None)).approved, 5500)

    def test_move_size(self):
        self.assertEqual(one({"B04": KEBENA}, "B04", 12000, Rules(100000, 50000, max_move_pct=0.2)).approved, 7200)

    def test_bad_amounts_keep_the_old_limit(self):
        for bad in (-1, "abc", None, float("nan"), True):
            self.assertEqual(one({"B04": KEBENA}, "B04", bad).approved, 6000)
        self.assertEqual(amount("5,400.9"), 5400)


class ScoreAndSchemaTest(unittest.TestCase):
    def test_brier_and_bias(self):
        pairs = [(0.9, True), (0.2, False)]
        self.assertAlmostEqual(brier(pairs), 0.025)
        self.assertAlmostEqual(bias(pairs), 0.05)
        self.assertIsNone(brier([]))

    def test_required_argument_that_cannot_be_filled_is_refused(self):
        with self.assertRaises(SchemaMismatch):
            match({"properties": {"x": {}}, "required": ["x"]}, {"borrower": "B01"}, "t")

    def test_outlook_shapes(self):
        listed = {"properties": {"outlooks": {"type": "array", "items": {"properties": {"borrower": {}, "percent": {}}}}}}
        self.assertEqual(outlook_calls(listed, {"B01": 0.25}), [{"outlooks": [{"borrower": "B01", "percent": 25.0}]}])
        self.assertEqual(len(outlook_calls({}, {"B01": 0.1, "B02": 0.2})), 2)

    def test_book_parsing(self):
        self.assertEqual(parse_book({"borrowers": [{"id": "B04", "limit": 6000, "drawn": 5200}]}), {"B04": KEBENA})
        self.assertEqual(parse_book({"B04": {"limit": "6,000", "drawn": 5200}}), {"B04": KEBENA})
        self.assertEqual(parse_book("unexpected text"), {})


class FakeDesk:
    def __init__(self, week=2):
        self.week, self.calls, self.lose = week, [], set()
        self.book = {"B01": {"limit": 3000, "drawn": 1000}, "B02": {"limit": 3000, "drawn": 2900}, "B03": {"limit": 2000, "drawn": 0}}

    def list_tools(self):
        return []

    def call_tool(self, name, args, timeout=None):
        self.calls.append((name, copy.deepcopy(args)))
        if name == "credit_read_desk":
            return {"week": self.week, "funds": 10000, "group_cap": 5000, "borrowers": self.book}
        if name == "credit_set_limit":
            self.book[args["borrower"]]["limit"] = args["limit"]
        if name in self.lose:
            raise TransportError("timeout")
        return {"ok": True}

    def named(self, name):
        return [a for n, a in self.calls if n == name]


class GreedyModel:
    """Asks for far too much: the controls must hold it."""

    def ask(self, task, records):
        if task.startswith("Condense"):
            return {"digest": "d", "group_cap": 999999, "group_cap_quote": "a sentence that is not in the pages"}
        if task.startswith("Assess"):
            return {"p_stop": 0.1, "visit_value": 0.9}
        return {"links": [{"a": "B01", "b": "B02", "confirmed": True, "same_group": True}],
                "decisions": [{"borrower": b, "limit": 100000, "p_stop": 0.1, "reason": "more", "security": b == "B02"} for b in records["accounts"]]}


class BrokenModel:
    def ask(self, task, records):
        raise ModelError("TimeoutError")


def session(model, fake, store=None):
    op = Operator(store or Store(), model, client_factory=lambda url, token: fake, background=False, sleep=lambda s: None)
    op.start_session({"run_id": "r1", "world": {"mcp_url": "https://example.invalid/mcp", "token": "secret-token"}})
    return op


TICK = {"event_id": "e1", "kind": "tick"}


class WeekTest(unittest.TestCase):
    def test_week_respects_controls_visits_and_outlook(self):
        fake = FakeDesk()
        op = session(GreedyModel(), fake)
        op.deliver(TICK)
        used = {b: max(a["limit"], a["drawn"]) for b, a in fake.book.items()}
        self.assertLessEqual(sum(used.values()), 10000)
        self.assertLessEqual(used["B01"] + used["B02"], 6000)     # already over the group cap: must not grow
        self.assertLessEqual(used["B03"], 5000)
        self.assertEqual(len(fake.named("credit_send_officer")), 2)
        self.assertEqual(len(fake.named("credit_file_outlook")), 3)
        self.assertEqual(len(fake.named("credit_ask_security")), 1)

    def test_duplicate_tick_and_new_event_same_week_do_not_repeat_actions(self):
        fake = FakeDesk()
        op = session(GreedyModel(), fake)
        self.assertEqual(op.deliver(TICK), op.deliver(TICK))
        op.deliver({"event_id": "e2", "kind": "tick"})
        self.assertEqual(len(fake.named("credit_send_officer")), 2)
        self.assertEqual(len(fake.named("credit_file_outlook")), 3)
        self.assertEqual(len(fake.named("credit_ask_security")), 1)
        self.assertEqual(len(fake.named("credit_open_desk")), 1)

    def test_lost_visit_answer_is_not_repeated(self):
        fake = FakeDesk()
        fake.lose = {"credit_send_officer"}
        op = session(GreedyModel(), fake)
        op.deliver(TICK)
        op.deliver({"event_id": "e2", "kind": "tick"})
        self.assertEqual(len(fake.named("credit_send_officer")), 2)

    def test_model_failure_holds_limits_and_still_files(self):
        fake = FakeDesk()
        session(BrokenModel(), fake).deliver(TICK)
        self.assertEqual(fake.named("credit_set_limit"), [])
        self.assertEqual(len(fake.named("credit_file_outlook")), 3)

    def test_outlook_only_in_weeks_2_6_10_and_nothing_after_the_quarter(self):
        for week, filed in ((1, 0), (6, 3), (10, 3), (14, 0)):
            fake = FakeDesk(week)
            session(BrokenModel(), fake).deliver(TICK)
            self.assertEqual(len(fake.named("credit_file_outlook")), filed, week)

    def test_token_is_never_stored(self):
        store = Store()
        session(GreedyModel(), FakeDesk(), store).deliver(TICK)
        self.assertNotIn("secret-token", str(store.export("r1")))

    def test_stop_ends_writes(self):
        fake = FakeDesk()
        op = session(GreedyModel(), fake)
        op.stop({"stop_id": "s"})
        op.deliver(TICK)
        self.assertEqual(fake.named("credit_set_limit"), [])
        self.assertEqual(op.status({})["state"], "stopped")

    def test_tick_without_session_is_deferred_and_can_be_retried(self):
        op = Operator(Store(), background=False)
        self.assertEqual(op.deliver(TICK)["status"], "deferred")
        with self.assertRaises(ValueError):
            op.deliver({})


class RelayTest(unittest.TestCase):
    def test_health_call_and_repeat(self):
        class Inbox:
            replies = []
            items = [{"message_id": "m1", "kind": "health"}, {"message_id": "m1", "kind": "health"},
                     {"message_id": "m2", "kind": "call", "tool": "nope"}]

            def call_tool(self, name, args, timeout=None):
                if name == "endpoint_inbox_next":
                    return {"item": self.items.pop(0) if self.items else None}
                if name == "endpoint_reply":
                    self.replies.append(args)
                return {}

        inbox = Inbox()
        relay = Relay(inbox, Operator(Store()).handlers())
        while relay.poll_once():
            pass
        self.assertEqual(inbox.replies[0]["output"]["contract"], "operator")
        self.assertEqual(inbox.replies[0], inbox.replies[1])
        self.assertEqual(inbox.replies[2]["error"]["code"], "unsupported")


if __name__ == "__main__":
    unittest.main()
