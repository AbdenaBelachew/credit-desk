"""Minimal MCP client over Streamable HTTP (JSON or SSE answers). Standard library only. The token is never logged."""
import json
import threading
import urllib.error
import urllib.request

PROTOCOL = "2025-06-18"


class ToolError(RuntimeError):
    """The server answered and refused the call."""


class TransportError(RuntimeError):
    """No trustworthy answer: the call may or may not have happened."""


class McpClient:
    def __init__(self, url: str, token: str, timeout: float = 60.0):
        if not url.startswith("https://") and not url.startswith("http://127.0.0.1"):
            raise ValueError("the MCP address must be https")
        self.url, self._token, self.timeout = url, token, timeout
        self._session, self._ready, self._id = None, False, 0
        self._lock = threading.Lock()

    def _post(self, body: dict, timeout: float | None = None):
        headers = {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL}
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as res:
                self._session = res.headers.get("Mcp-Session-Id") or self._session
                if "id" not in body:
                    return None
                if "text/event-stream" in (res.headers.get("Content-Type") or ""):
                    for line in res:
                        if line.startswith(b"data:"):
                            msg = json.loads(line[5:])
                            if msg.get("id") == body["id"]:
                                return msg
                    raise TransportError("stream ended without an answer")
                return json.loads(res.read())
        except urllib.error.HTTPError as e:
            self._ready, self._session = False, None
            raise TransportError(f"http_{e.code}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            self._ready, self._session = False, None
            raise TransportError(type(e).__name__) from None

    def _rpc(self, method: str, params: dict, timeout: float | None = None):
        self._id += 1
        msg = self._post({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}, timeout)
        if "error" in msg:
            raise ToolError(str(msg["error"].get("message", msg["error"]))[:500])
        return msg.get("result") or {}

    def _ensure(self):
        if not self._ready:
            self._rpc("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "credit-desk", "version": "0.1"}})
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
            self._ready = True

    def list_tools(self) -> list[dict]:
        with self._lock:
            self._ensure()
            return self._rpc("tools/list", {}).get("tools", [])

    def call_tool(self, name: str, args: dict, timeout: float | None = None):
        """Returns structuredContent, else parsed JSON text, else the text itself."""
        with self._lock:
            self._ensure()
            result = self._rpc("tools/call", {"name": name, "arguments": args}, timeout)
        text = "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        if result.get("isError"):
            raise ToolError(text[:500])
        if result.get("structuredContent") is not None:
            return result["structuredContent"]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text
