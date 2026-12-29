#!/usr/bin/env python3
"""One unattended Meitav login attempt, for the owner's scheduled job.

Reads MEITAV_ID_NUMBER and MEITAV_PHONE from the environment (injected by
`infisical run`). Never prints the ID, the phone or the OTP.

Kept out of server.py on purpose: the MCP `login` tool must keep asking for the
ID, so an AI agent cannot start a login with a stored identity number.

Exit codes: 0 logged in, 1 login failed (blocks further runs), 3 preflight failed
(nothing was submitted), 4 blocked by an earlier failure.
"""
from __future__ import annotations

import asyncio
import os
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BLOCK_FILE = Path.home() / ".meitav" / "unattended-blocked"
CHAT_DB = Path.home() / "Library" / "Messages" / "chat.db"


def redact(text: str, *secrets: str) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[redacted]")
    return re.sub(r"\d{4,}", "[redacted]", text)


def messages_error(db: Path = CHAT_DB) -> str | None:
    """Prove the OTP will be readable BEFORE an SMS is requested."""
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            conn.execute("SELECT 1 FROM message LIMIT 1").fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return f"cannot read Messages ({exc}); Full Disk Access is missing for this job"
    return None


def main(argv: list[str]) -> int:
    # pop: Chromium and the OTP reader are child processes and must not inherit these.
    id_number = os.environ.pop("MEITAV_ID_NUMBER", "")
    phone = os.environ.pop("MEITAV_PHONE", "")

    error = messages_error()
    if error:
        print(f"PREFLIGHT: {error}")
        return 3
    if "--check-messages" in argv:
        print("OK: Messages is readable")
        return 0

    if os.environ.get("CLAUDECODE"):
        print("PREFLIGHT: refusing to log in from an AI agent session")
        return 3
    if BLOCK_FILE.exists():
        print(f"BLOCKED: an earlier login failed. Check it, then delete {BLOCK_FILE}")
        return 4
    if not re.fullmatch(r"\d{9}", id_number) or not re.fullmatch(r"\d{10}", phone):
        print("PREFLIGHT: MEITAV_ID_NUMBER (9 digits) or MEITAV_PHONE (10 digits) missing or malformed")
        return 3

    import server

    try:
        result = asyncio.run(server.tool_login(phone, id_number))
    except Exception as exc:  # a crash may come after the form was submitted
        result = f"login crashed: {type(exc).__name__}: {exc}"
    print(redact(result, id_number, phone))
    if result.startswith("✅"):
        return 0
    # One failure stops the schedule: repeated bad logins could lock the account.
    BLOCK_FILE.touch(mode=0o600)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
