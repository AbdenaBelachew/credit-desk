"""Relay transport (Sim Hours contracts doc, section 9): connect out, take items, ack, work, reply."""
import logging
import time

from .mcp import ToolError, TransportError

log = logging.getLogger("credit_desk")


class Relay:
    def __init__(self, client, handlers: dict):
        self.client, self.handlers = client, handlers
        self.replies = {}           # message_id -> reply: an item offered again gets the same answer

    def answer(self, item: dict) -> dict:
        mid = item["message_id"]
        tool = "describe" if item.get("kind") == "health" else item.get("tool")
        if item.get("kind") == "webhook":
            return {"message_id": mid, "output": {}}
        handler = self.handlers.get(tool) if item.get("kind") in ("call", "health") else None
        if handler is None:
            return {"message_id": mid, "error": {"code": "unsupported"}}
        try:
            return {"message_id": mid, "output": handler(item.get("args") or {})}
        except ValueError:
            return {"message_id": mid, "error": {"code": "invalid_input"}}
        except Exception as e:
            log.exception("handler failed tool=%s", tool)
            return {"message_id": mid, "error": {"code": "internal_error", "message": type(e).__name__}}

    def poll_once(self, wait_s: int = 2) -> bool:
        got = self.client.call_tool("endpoint_inbox_next", {"wait_s": wait_s}, timeout=wait_s + 30)
        item = got.get("item") if isinstance(got, dict) else None
        if not item or not item.get("message_id"):
            return False
        mid = item["message_id"]
        reply = self.replies.get(mid)
        if reply is None:
            reply = self.replies[mid] = self.answer(item)
        self.client.call_tool("endpoint_reply", reply)
        try:                                    # acknowledged after the reply, so an unanswered item comes again
            self.client.call_tool("endpoint_inbox_ack", {"message_id": mid})
        except (ToolError, TransportError):
            pass
        log.info("relay answered kind=%s tool=%s", item.get("kind"), item.get("tool"))
        return True

    def forever(self):
        delay = 1.0
        while True:
            try:
                self.poll_once()
                delay = 1.0
            except (ToolError, TransportError) as e:
                log.warning("relay poll failed: %s", type(e).__name__)
                time.sleep(delay)
                delay = min(delay * 2, 10.0)
