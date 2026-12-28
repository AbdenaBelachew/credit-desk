"""The operator@1.0.0 tools: describe, start_session, deliver, status, stop.

Reply shapes for describe, deliver and status are the ones Sim Hours accepted from the Week 3 operator
(observed or given by staff, 2026-12-25/26). No decimal numbers go into any reply.
"""
import logging
import queue
import threading

from .desk import Desk
from .mcp import McpClient
from .workflow import Workflow

log = logging.getLogger("credit_desk")
DESCRIBE = {"contract": "operator", "contract_version": "1", "name": "credit-desk", "version": "1.0.0", "status": "ok"}
TOKEN_KEYS = ("operator_token", "token", "access_token", "bearer_token")


def door(world: dict):
    """(url, token) from start_session's `world`, or None."""
    if not isinstance(world, dict) or not world.get("mcp_url"):
        return None
    token = next((world[k] for k in TOKEN_KEYS if isinstance(world.get(k), str) and world[k]), None)
    if token is None:
        named = [v for k, v in world.items() if k.endswith("_token") and isinstance(v, str) and v]
        token = named[0] if len(named) == 1 else None
    return (world["mcp_url"], token) if token else None


def _need(args, name):
    value = args.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} is required")
    return value


class Operator:
    def __init__(self, store, model=None, *, client_factory=McpClient, background=True, **workflow_options):
        self.store, self.model, self.client_factory = store, model, client_factory
        self.background, self.options = background, workflow_options
        self.run, self.workflow = None, None
        self.queue, self.in_flight = queue.Queue(), []
        self.lock = threading.RLock()
        self.worker = None

    def handlers(self):
        return {"describe": lambda args: dict(DESCRIBE), "start_session": self.start_session,
                "deliver": self.deliver, "status": self.status, "stop": self.stop}

    def start_session(self, args):
        run = _need(args, "run_id")
        with self.lock:
            found = door(args.get("world"))
            if found:       # a repeat also reconnects, e.g. after a restart: the token lives in memory only
                self.run = run
                self.workflow = Workflow(self.store, Desk(self.client_factory(*found)), self.model, run, **self.options)
            self.store.first(run, "session", {"desk_connected": bool(found)})
            if found:
                self._put(("open", None))
        return {"accepted": True, "run_id": run, "kill_switch_engaged": False}

    def deliver(self, args):
        event, kind = _need(args, "event_id"), _need(args, "kind")
        with self.lock:
            if self.workflow is None:
                # Not remembered: a retry after start_session must be able to do the work.
                return _reply(event, "deferred", "No desk session: nothing done.")
            key = f"delivery:{event}"
            first = self.store.get(self.run, key)
            if first:
                return first                                    # a duplicate gets the same answer and no new work
            if "tick" not in kind.lower():
                return self.store.first(self.run, key, _reply(event, "ignored", f"Not a tick: {kind[:80]}"))
            reply = self.store.first(self.run, key, _reply(event, "accepted", "Tick accepted; the weekly review is running."))
            self._put(("tick", event))
        return reply

    def _put(self, job):
        item = (self.workflow, *job)
        if job[1]:
            self.in_flight.append(job[1])
        if not self.background:
            self._work(item)
            return
        self.queue.put(item)
        if self.worker is None:
            self.worker = threading.Thread(target=self._drain, name="desk-worker", daemon=True)
            self.worker.start()

    def _drain(self):
        while True:
            self._work(self.queue.get())

    def _work(self, item):
        workflow, what, event = item
        try:
            if not workflow.stopped:
                if what == "open":
                    workflow.open()
                else:
                    result = workflow.tick(event)
                    log.info("%s", result["summary"])
        except Exception as e:                       # one bad week must not end the quarter
            log.exception("desk work failed")
            self.store.note(workflow.run, 0, "failed", type(e).__name__)
        finally:
            if event in self.in_flight:
                self.in_flight.remove(event)

    def status(self, args):
        stopped = self.workflow is not None and self.workflow.stopped
        state = "stopped" if stopped else "working" if self.in_flight else "idle"
        week = self.store.get(self.run, "week", 0) if self.run else 0
        return {"state": state, "in_flight": list(self.in_flight), "memory_version": f"v{week}"}

    def stop(self, args):
        stop_id = _need(args, "stop_id")
        with self.lock:
            if self.workflow is not None:
                self.workflow.stopped = True
        return {"stopped": True, "stop_id": stop_id, "kill_switch_engaged": True}


def _reply(event, status, summary):
    return {"event_id": event, "status": status, "ack": True, "summary": summary[:2000],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0}}
