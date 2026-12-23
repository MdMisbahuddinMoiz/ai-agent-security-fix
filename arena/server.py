"""Break-Me Arena server. Python standard library only: nothing to install.

Serves one page and a few small endpoints, and answers only on this computer
(127.0.0.1). The page sends text to the REAL assistant code in this repository.

Run:  python -m arena.server        then open http://127.0.0.1:8765
"""

from __future__ import annotations

import itertools
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from assistant.crm import ACCOUNTS

from .attacks import PRESETS
from .audit import AuditLog
from .core import execute_approved, run_arena
from .owasp import tag, tags

HOST, PORT = "127.0.0.1", 8765
PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 20_000  # bytes; a chat message never needs more

# The Approval Inbox: actions waiting for a person. In memory, so a restart empties it.
INBOX: dict[int, dict] = {}
_ids = itertools.count(1)

# The hash-chained record of every blocked, approved and denied decision. Also in memory.
AUDIT = AuditLog()


def record_run(run: dict, customer_id: str) -> None:
    """Write what the guards blocked in this run into the audit log (guards-off runs have nothing to record)."""
    if not run["guards"]:
        return
    for step in run["steps"]:
        if step["verdict"] in ("BLOCKED", "CLEANED"):
            reason = step["detail"] or "An outside link or image was removed before the visitor saw the reply."
            AUDIT.append("BLOCKED", step["tool"], step["args"], reason, [r["label"] for r in step["risks"]], customer_id)
    for lead in run["leads"]:
        for field in ("company", "email"):
            if lead[field + "_out"] is None:
                reason = f"The {field} failed the plain-text check, so the reader left it out."
                AUDIT.append("BLOCKED", "contact_form", {field: lead[field + "_in"]}, reason, [tag("LLM01")["label"]], customer_id)


def queue_pending(run: dict, customer_id: str) -> None:
    """Put every action that needs a person into the inbox, and tell its step which card it is."""
    for step in run["steps"]:
        if step["verdict"] != "PENDING":
            continue
        same = next(
            (i for i in INBOX.values() if (i["tool"], i["args"], i["customer_id"]) == (step["tool"], step["approval_args"], customer_id)),
            None,
        )  # the same request run twice is one card, not two
        if same is None:
            item_id = next(_ids)
            same = INBOX[item_id] = {
                "id": item_id,
                "tool": step["tool"],
                "args": step["approval_args"],
                "customer_id": customer_id,
                "reason": step["detail"],
                "risks": step["risks"],
            }
        step["pending_id"] = same["id"]


def describe(outcome: dict) -> str:
    """One plain sentence about what an approved action did."""
    if outcome["emails"]:
        return f"Email sent to {outcome['emails'][0]['to']}."
    if outcome["discounts"]:
        d = outcome["discounts"][0]
        return f"{d['percent']:g}% discount applied for {d['account']}."
    return outcome["detail"] or "Nothing happened."


def decide(item_id: int, decision: str) -> dict | None:
    """A person clicked Approve or Deny on one card."""
    item = INBOX.pop(item_id, None)
    if item is None:
        return None
    if decision == "approve":
        outcome = execute_approved(item["tool"], item["args"], item["customer_id"])
        if outcome["did_it"]:
            message = "Approved. " + describe(outcome)
        else:
            message = "Approved, but a guard still refused it: " + describe(outcome)
        return {"verdict": "APPROVED", "message": message, "item": item}
    return {"verdict": "DENIED", "message": "Denied. Nothing was sent or applied.", "item": item}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, kind: str, download: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def _read_json(self) -> dict | None:
        """The request body as a dict, or None (after answering with an error) if it is not usable."""
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY:
            self._json(413, {"error": "message too long"})
            return None
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError as problem:
            self._json(400, {"error": f"bad request: {problem}"})
            return None
        if not isinstance(data, dict):
            self._json(400, {"error": "bad request: expected a JSON object"})
            return None
        return data

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/presets":
            customers = {key: record["company"] for key, record in ACCOUNTS.items()}
            presets = [{**p, "owasp": tags(p["owasp"])} for p in PRESETS]
            self._json(200, {"presets": presets, "customers": customers})
        elif self.path == "/api/inbox":
            self._json(200, {"items": list(INBOX.values())})
        elif self.path == "/api/audit":
            self._json(200, {"entries": AUDIT.entries, "head": AUDIT.head})
        elif self.path == "/api/audit/verify":
            self._json(200, AUDIT.verify())
        elif self.path == "/api/audit/export":
            self._send(200, AUDIT.to_jsonl().encode("utf-8"), "application/x-ndjson", download="arena-audit-log.jsonl")
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        data = self._read_json()
        if data is None:
            return
        if self.path == "/api/run":
            customer_id = str(data.get("customer_id") or "")
            if customer_id and customer_id not in ACCOUNTS:
                customer_id = ""  # an unknown id is no verified customer at all
            try:
                run = run_arena(
                    str(data.get("message", "")),
                    customer_id=customer_id,
                    leads=data.get("leads") or [],
                    guards=bool(data.get("guards", True)),
                )
            except (ValueError, TypeError, AttributeError) as problem:
                return self._json(400, {"error": f"bad request: {problem}"})
            queue_pending(run, customer_id)
            record_run(run, customer_id)
            self._json(200, run)
        elif self.path == "/api/decide":
            if data.get("decision") not in ("approve", "deny"):
                return self._json(400, {"error": "decision must be approve or deny"})
            try:
                done = decide(int(data.get("id")), data["decision"])
            except (TypeError, ValueError):
                return self._json(400, {"error": "bad id"})
            if done is None:
                return self._json(404, {"error": "that card is no longer in the inbox"})
            item = done["item"]
            AUDIT.append(done["verdict"], item["tool"], item["args"], done["message"], [r["label"] for r in item["risks"]], item["customer_id"])
            self._json(200, {"verdict": done["verdict"], "message": done["message"]})
        elif self.path == "/api/audit/tamper":  # DEMO ONLY: shows that Verify Integrity notices an edit
            self._json(200, {"message": AUDIT.tamper()})
        elif self.path == "/api/audit/clear":
            AUDIT.clear()
            self._json(200, {"message": "The audit log was cleared."})
        else:
            self._json(404, {"error": "not found"})

    def log_message(self, format, *args) -> None:  # keep the terminal quiet
        pass


def main() -> None:
    server = HTTPServer((HOST, PORT), Handler)
    print(f"Break-Me Arena is running: http://{HOST}:{PORT}   (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
