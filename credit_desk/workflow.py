"""One weekly tick: read, assess, visit, allocate, guard, act, file, record."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from . import analyst as roles
from .desk import Desk, outlook_calls, parse_book, parse_funds, parse_group_cap, parse_week
from .guard import BadAmount, Proposal, Rules, amount, groups_from_links, plan
from .mcp import ToolError, TransportError

log = logging.getLogger("credit_desk")
OUTLOOK_WEEKS = (2, 6, 10)
VISITS_PER_WEEK = 2
QUARTER_WEEKS = 13
PRIOR_P_STOP = 0.15     # policy assumption, used only when no assessment exists; revisit after each valued quarter
CLOSED_WORDS = ("closed", "over", "valued", "ended")


class Workflow:
    def __init__(self, store, desk: Desk, model, run: str, *, group_cap_env=None, max_move_env=None, sleep=time.sleep):
        self.store, self.desk, self.model, self.run, self.sleep = store, desk, model, run, sleep
        self.group_cap_env, self.max_move_env = group_cap_env, max_move_env
        self.stopped = False

    # ---------- reading ----------
    def _read(self, tool, **values):
        """Reads are safe to repeat."""
        for attempt in range(3):
            try:
                return self.desk.call(tool, **values)
            except (TransportError, ToolError) as e:
                error = e
                if attempt < 2:
                    self.sleep(2 ** (attempt + 1))
        log.warning("read failed tool=%s error=%s", tool, type(error).__name__)
        return {"unavailable": type(error).__name__}

    def open(self):
        if not self.store.get(self.run, "opened"):
            try:
                self.desk.call("credit_open_desk")
            except ToolError as e:
                self.store.note(self.run, 0, "open_refused", str(e))   # e.g. already open after a restart
            self.store.put(self.run, "opened", True)

    def _state(self):
        """The books are ready a few virtual minutes after opening, so wait for them."""
        state = {}
        for attempt in range(6):
            state = self._read("credit_read_desk")
            if parse_book(state):
                break
            if attempt < 5:
                self.sleep(5)
        return state

    # ---------- acting ----------
    def _act(self, week, key, tool, send, *, repeat_safe=False):
        """At most once. A lost answer stays 'pending' and is only repeated when repeating cannot do harm."""
        if self.stopped:
            return None
        done = self.store.action(self.run, key)
        if done and (done[0] == "done" or (done[0] == "pending" and not repeat_safe)):
            return done[1]
        self.store.begin_action(self.run, key, send["args"])
        try:
            result = self.desk.raw(tool, send["args"])
        except ToolError as e:
            self.store.end_action(self.run, key, "failed", str(e))
            self.store.note(self.run, week, "refused_by_desk", {"action": key, "error": str(e)})
            return None
        except TransportError as e:
            self.store.note(self.run, week, "answer_lost", {"action": key, "error": str(e)})
            return None
        self.store.end_action(self.run, key, "done", result)
        return result

    def _send(self, week, key, tool, repeat_safe=False, **values):
        try:
            from .desk import match
            args = match(self.desk.schemas().get(tool), values, tool)
        except Exception as e:          # schema mismatch or schema unreadable: record it, never guess
            self.store.note(self.run, week, "not_sent", {"action": key, "error": str(e)})
            return None
        return self._act(week, key, tool, {"args": args}, repeat_safe=repeat_safe)

    # ---------- the model roles ----------
    def _ask(self, week, role, task, records):
        if self.model is None:
            return {}
        try:
            return self.model.ask(task, records)
        except roles.ModelError as e:
            self.store.note(self.run, week, "model_failed", {"role": role, "error": str(e)})
            return {}

    def _handbook(self, week):
        cached = self.store.get(self.run, "handbook")
        if cached:
            return cached
        pages = {p: self._read("credit_read_page", page=p) for p in ("handbook", "closed-files")}
        self.store.note(self.run, week, "pages", pages)
        out = self._ask(week, "handbook", roles.HANDBOOK, pages)
        if not out:
            return {"digest": str(pages)[:2500]}
        text = " ".join(str(pages).split())
        found = {"digest": str(out.get("digest", ""))[:2500]}
        # A limit read by the model counts only if the sentence it quotes really is in the pages.
        for name, quote in (("group_cap", "group_cap_quote"), ("max_move_pct", "max_move_quote")):
            q = " ".join(str(out.get(quote) or "").split())
            if out.get(name) is not None and len(q) > 10 and q in text:
                found[name] = out[name]
        self.store.put(self.run, "handbook", found)
        return found

    # ---------- one week ----------
    def tick(self, event_id: str) -> dict:
        self.open()
        state = self._state()
        week = parse_week(state) or self.store.get(self.run, "week", 0) + 1
        self.store.put(self.run, "week", week)
        self.store.note(self.run, week, "desk", state)

        status = str(state.get("status") or state.get("phase") or "").lower() if isinstance(state, dict) else ""
        if week > QUARTER_WEEKS or any(w in status for w in CLOSED_WORDS):
            self.store.note(self.run, week, "final_reading", state)
            return {"week": week, "summary": f"Week {week}: quarter over, desk read and recorded."}

        # A week is reviewed once, so a second event cannot move a limit twice.
        done = self.store.get(self.run, f"worked:w{week}")
        if done:
            return done

        book = parse_book(state)
        if not book:
            self.store.note(self.run, week, "no_book", "desk state not understood; nothing changed")
            return {"week": week, "summary": f"Week {week}: desk state not understood, no action taken."}

        handbook = self._handbook(week)
        market = self._read("credit_read_page", page="market")
        memory = self.store.get(self.run, "borrowers", {})

        def gather(b):
            return b, {"file": self._read("credit_read_file", borrower=b), "statement": self._read("credit_read_statement", borrower=b)}

        records = dict(map(gather, sorted(book)))
        self.store.note(self.run, week, "records", records)

        def assess(b, officer=None):
            return self._ask(week, f"borrower:{b}", roles.BORROWER, {
                "borrower": b, "week": week, "limit": book[b].limit, "drawn": book[b].drawn, "handbook": handbook.get("digest"),
                "records": records[b], "officer": officer, "last_week": memory.get(b)})

        with ThreadPoolExecutor(max_workers=5) as pool:
            findings = dict(zip(sorted(book), pool.map(assess, sorted(book))))

        # Officer: the two borrowers where seeing more would change most, weighted by money at risk.
        def value(b):
            try:
                v = float(findings[b].get("visit_value", 0))
            except (TypeError, ValueError):
                v = 0.0
            return v * max(book[b].used, 1)

        for b in sorted(book, key=value, reverse=True):
            if self.store.count_actions(self.run, f"w{week}:visit:") >= VISITS_PER_WEEK or value(b) <= 0:
                break
            seen = self._send(week, f"w{week}:visit:{b}", "credit_send_officer", borrower=b,
                              reason=str(findings[b].get("watch") or "check the file against the business")[:300])
            if seen is not None:
                records[b]["officer"] = seen
                findings[b] = assess(b, seen) or findings[b]

        funds = parse_funds(state)
        caps = [c for c in (parse_group_cap(state), self.group_cap_env, handbook.get("group_cap")) if c is not None]
        group_cap = None
        if caps:
            try:
                group_cap = min(amount(c) for c in caps)
            except BadAmount:
                pass
        move = self.max_move_env if self.max_move_env is not None else handbook.get("max_move_pct")
        rules = Rules(funds=funds, group_cap=group_cap, max_move_pct=roles.probability(move, None) if move is not None else None)

        answer = self._ask(week, "portfolio", roles.PORTFOLIO, {
            "week": week, "funds": funds, "group_cap": group_cap, "handbook": handbook.get("digest"), "market": market,
            "accounts": {b: {"limit": a.limit, "drawn": a.drawn} for b, a in book.items()}, "findings": findings})

        # Connected groups only ever grow within a quarter: a later model answer cannot quietly split one.
        links = {tuple(x) for x in self.store.get(self.run, "links", [])}
        for link in answer.get("links") or []:
            if isinstance(link, dict) and link.get("confirmed") is True and link.get("same_group") is True:
                links.add((str(link.get("a")), str(link.get("b"))))
        self.store.put(self.run, "links", sorted(links))
        groups = groups_from_links(book, links)

        advice = {str(d.get("borrower")): d for d in answer.get("decisions") or [] if isinstance(d, dict)}
        proposals, chances = [], {}
        for b, acct in book.items():
            d, f = advice.get(b, {}), findings.get(b) or {}
            last = (memory.get(b) or {}).get("p_stop", PRIOR_P_STOP)
            p = roles.probability(d.get("p_stop"), roles.probability(f.get("p_stop"), last))
            chances[b] = p
            proposals.append(Proposal(b, d.get("limit", acct.limit),
                                      str(d.get("reason") or "No assessment this week: limit held.")[:500],
                                      p_stop=p, priority=roles.probability(d.get("priority"), 0.0)))

        decisions = plan(book, proposals, rules, groups)
        for dec in decisions:
            b = dec.borrower
            entry = {"borrower": b, "old": dec.old, "requested": dec.requested, "approved": dec.approved, "reason": dec.reason,
                     "checks": list(dec.checks), "p_stop": chances[b], "group": groups[b], "evidence": (findings.get(b) or {}).get("findings"),
                     "who_pays": advice.get(b, {}).get("who_pays"), "reverse_if": advice.get(b, {}).get("reverse_if")}
            self.store.note(self.run, week, "decision", entry)
            if dec.changed:
                # A limit is an absolute value, so sending the same one twice is harmless.
                self._send(week, f"w{week}:limit:{b}:{dec.approved}", "credit_set_limit", repeat_safe=True,
                           borrower=b, limit=dec.approved, reason=dec.reason)
            if advice.get(b, {}).get("security") is True and not self.store.get(self.run, f"secured:{b}"):
                reason = str(advice[b].get("security_reason") or dec.reason)[:500]
                if self._send(week, f"w{week}:security:{b}", "credit_ask_security", borrower=b, reason=reason) is not None:
                    self.store.put(self.run, f"secured:{b}", week)

        if week in OUTLOOK_WEEKS:
            self.file_outlook(week, chances)

        self.store.put(self.run, "borrowers", {b: {"p_stop": chances[b], "week": week, "watch": (findings.get(b) or {}).get("watch"),
                                                   "limit": next(d.approved for d in decisions if d.borrower == b)} for b in book})
        changed = sum(d.changed for d in decisions)
        stopped_by_guard = sum(bool(d.checks) for d in decisions)
        result = {"week": week, "summary": f"Week {week}: {len(book)} borrowers reviewed, {changed} limits changed, {stopped_by_guard} corrected by controls."}
        self.store.put(self.run, f"worked:w{week}", result)
        return result

    def file_outlook(self, week, chances):
        chances = self.store.first(self.run, f"outlook:w{week}", chances)    # what was first filed is what is kept
        try:
            calls = outlook_calls(self.desk.schemas().get("credit_file_outlook"), chances)
        except Exception as e:
            self.store.note(self.run, week, "not_sent", {"action": "outlook", "error": str(e)})
            return
        for i, args in enumerate(calls):
            self._act(week, f"w{week}:outlook:{i}", "credit_file_outlook", {"args": args}, repeat_safe=True)
