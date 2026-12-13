"""Local end-to-end check without Agentverse.

    python -m spoilcheck.cli "Power went off at 2pm in Lagos. Pot of stew, rice from this morning, raw chicken in the freezer."
    python -m spoilcheck.cli --interactive      # keeps the session so follow-ups work
    python -m spoilcheck.cli --at 2026-12-14T19:30 "..."   # pretend it is this local time
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime

from .service import Spoilcheck


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="spoilcheck", description="Power's out. What can you still eat?")
    ap.add_argument("message", nargs="*", help="what you'd type in ASI:One")
    ap.add_argument("--interactive", "-i", action="store_true", help="chat with follow-ups")
    ap.add_argument("--at", help="pretend local time, ISO format (e.g. 2026-12-14T19:30)")
    ap.add_argument("--card", action="store_true", help="also print the ASI:One card JSON")
    args = ap.parse_args(argv)

    now_fn = None
    if args.at:
        fixed = datetime.fromisoformat(args.at)
        now_fn = lambda tz: fixed.replace(tzinfo=tz) if fixed.tzinfo is None else fixed.astimezone(tz)  # noqa: E731
    bot = Spoilcheck(now_fn=now_fn)
    session: str | None = None

    def run(text: str) -> None:
        nonlocal session
        reply = bot.handle_message(text, session)
        session = reply.session
        print(reply.text)
        if args.card and reply.card:
            print("\n--- card ---")
            print(json.dumps(json.loads(reply.card["card_payload"]), indent=2, ensure_ascii=False))

    if args.message:
        run(" ".join(args.message))
    if args.interactive or not args.message:
        print("Spoilcheck. Type your food situation (Ctrl+D to quit).")
        for line in sys.stdin:
            if line.strip():
                run(line.strip())
                print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

