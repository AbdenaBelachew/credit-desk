"""python -m credit_desk run            connect to the relay and answer Sim Hours
python -m credit_desk export RUN_ID  write runs/<RUN_ID>.json from the desk's memory
"""
import json
import logging
import os
import sys
from pathlib import Path

from .analyst import Model
from .guard import amount
from .mcp import McpClient
from .operator import Operator
from .relay import Relay
from .store import Store


def load_env(path=".env"):
    """Only CREDIT_DESK_* lines; real environment variables win."""
    p = Path(path)
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.startswith("CREDIT_DESK_"):
                os.environ.setdefault(key, value.strip().strip("\"'"))


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_env()
    env = os.environ
    store = Store(env.get("CREDIT_DESK_DB", "desk.db"))

    if argv[:1] == ["export"] and len(argv) == 2:
        Path("runs").mkdir(exist_ok=True)
        out = Path("runs") / f"{Path(argv[1]).name}.json"
        out.write_text(json.dumps(store.export(argv[1]), indent=2), encoding="utf-8")
        print(out)
        return 0

    if argv[:1] == ["run"]:
        url, key = env.get("CREDIT_DESK_RELAY_URL"), env.get("CREDIT_DESK_RELAY_KEY")
        if not url or not key:
            print("Set CREDIT_DESK_RELAY_URL and CREDIT_DESK_RELAY_KEY (see .env.example).", file=sys.stderr)
            return 2
        model = Model.from_env()
        if model is None:
            logging.warning("NO MODEL configured: limits will be held and outlooks filed from the prior.")
        cap = env.get("CREDIT_DESK_GROUP_CAP")
        move = env.get("CREDIT_DESK_MAX_MOVE_PCT")
        operator = Operator(store, model, group_cap_env=amount(cap) if cap else None,
                            max_move_env=float(move) if move else None)
        logging.info("credit desk connected; waiting for Sim Hours (Ctrl+C to stop)")
        try:
            Relay(McpClient(url, key), operator.handlers()).forever()
        except KeyboardInterrupt:
            return 0

    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
