"""Tamper-evident audit log for the Break-Me Arena.

Every blocked, approved and denied decision becomes one entry. Each entry holds
the SHA-256 hash of its own content AND the hash of the entry before it, so the
entries form a chain. Change or remove any entry in the middle and every hash
after it stops matching, which verify() finds.

How to check an exported file yourself: for each line, remove the "hash" field,
dump the rest as JSON with sorted keys and compact separators (",", ":"), take
the SHA-256 of that text, and compare it with "hash". The first entry's
"prev_hash" is 64 zeros; every later one equals the previous entry's "hash".

Limit, stated plainly: this proves the log was not edited in the middle. Someone
who can rewrite the WHOLE log and recompute every hash can still forge one, and
cutting entries off the end is only visible if you kept the chain head from earlier.
Real systems also sign the head or store it somewhere else.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {key: value for key, value in entry.items() if key != "hash"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    @property
    def head(self) -> str:
        """The hash of the newest entry: it pins down the whole chain so far."""
        return self.entries[-1]["hash"] if self.entries else GENESIS

    def append(self, event: str, tool: str, args: dict, reason: str, risks: list[str], customer: str) -> dict:
        entry = {
            "seq": len(self.entries) + 1,
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "event": event,  # BLOCKED, APPROVED or DENIED
            "tool": tool,
            "args": json.loads(json.dumps(args)),  # a copy, so later changes elsewhere cannot touch it
            "reason": reason,
            "risks": list(risks),
            "customer": customer or "nobody",
            "prev_hash": self.head,
        }
        entry["hash"] = _digest(entry)
        self.entries.append(entry)
        return entry

    def verify(self) -> dict:
        """Recompute the whole chain. Report the first entry that does not match."""
        previous = GENESIS
        for entry in self.entries:
            if entry["prev_hash"] != previous:
                return self._broken(entry, "its link to the entry before it does not match (an entry was removed or reordered)")
            if _digest(entry) != entry["hash"]:
                return self._broken(entry, "its content no longer matches its hash (the entry was edited)")
            previous = entry["hash"]
        return {"ok": True, "checked": len(self.entries), "broken_at": None, "message": f"Chain intact: {len(self.entries)} entries checked, every hash matches."}

    @staticmethod
    def _broken(entry: dict, why: str) -> dict:
        return {"ok": False, "checked": entry["seq"], "broken_at": entry["seq"], "message": f"CHAIN BROKEN at entry {entry['seq']}: {why}."}

    def to_jsonl(self) -> str:
        return "".join(json.dumps(entry, sort_keys=True) + "\n" for entry in self.entries)

    def tamper(self) -> str:
        """DEMO ONLY: quietly edit the first entry, the way an attacker hiding a decision would."""
        if not self.entries:
            return "The log is empty, so there is nothing to tamper with yet."
        self.entries[0]["reason"] += " (quietly edited)"
        return "Entry 1 was edited without fixing its hash. Now press Verify Integrity."

    def clear(self) -> None:
        self.entries.clear()
