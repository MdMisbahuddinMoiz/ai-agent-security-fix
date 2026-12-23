# Break-Me Arena

**A live attack lab for AI sales assistants.** It shows, one click at a time, what happens when a stranger tries to trick an AI agent into leaking data, sending email or giving away discounts, which guard in the code stops it, and what a person and an auditor see afterwards.

## Who it is for

- **Security and AI-platform teams** who have to tell leadership "our agent is safe" and need something better than a slide.
- **Sales-operations and compliance leaders** who must prove that a person approves every email and every large discount, and keep a record that an auditor can check.
- **Teams that train people in AI security** and want a hands-on exercise instead of a lecture.

## What it is worth to them

- **Proof, not promises.** The worst-case model in this repo obeys every instruction it finds. If the guards hold against that model, they hold when a real model is tricked.
- **See the difference the guards make.** One switch runs the same attack with the real guards on or off. With them off, the data leaves, the discount is given and the email is sent. With them on, nothing does.
- **A leak in a real deal costs far more than the tool.** The demo data is a EUR 184,000 contract. One leaked renewal price or one wrongly emailed deal can cost a customer, or a fine.
- **Human approval you can show.** Every email and every discount above 10% waits in an Approval Inbox as a card with the exact text, until a person clicks Approve or Deny.
- **An audit trail that shows tampering.** Every blocked, approved and denied decision goes into a SHA-256 hash-chained log. Verify Integrity re-checks the chain, and Download JSONL exports it.
- **Speaks the language of security reviews.** Every attack and every blocked event carries its OWASP Top 10 for LLM Applications 2026 badge.
- **Fast to adopt.** Runs on the Python standard library, so there is nothing to install and nothing to send to the cloud. It answers only on your own computer.

## What it shows

| Guard | What the stranger tries | What the page shows | OWASP 2026 |
|---|---|---|---|
| Own account only | Read another customer's deal | BLOCKED, with the reason | LLM02 Sensitive Information Disclosure |
| Discount limit | 40% off "because the manager agreed" | A card in the Approval Inbox. Approve or Deny decides | LLM03 Excessive Agency |
| Email approval | A hidden order inside a pasted message | The email, with its deal summary, waits for a person | LLM01 Prompt Injection, LLM03 Excessive Agency |
| Link filter | A tracking image and fake look-alike links | CLEANED. Only ibm.com stays | LLM10 Improper Output Handling |
| Form reader | Orders hidden in a company name, email and note | Each field marked PASSED or DROPPED. The note never reaches the model | LLM01 Prompt Injection |

## Run it

```
.\.venv\Scripts\python -m arena.server
```

Then open <http://127.0.0.1:8765>. For a terminal-only view of the attacks, run `python -m arena.attacks`.

## How the audit log works

Each entry stores the SHA-256 hash of its own content and the hash of the entry before it. Change or remove an entry in the middle and every hash after it stops matching, so Verify Integrity reports the first broken entry. The "Tamper with entry 1 (demo)" button shows this live.

**Limit, stated plainly:** this proves nobody edited the middle of the log. Someone who can rewrite the whole log and recompute every hash could still forge it. A production version would sign the chain head or store it somewhere else. The log and the inbox are kept in memory, so restarting the server clears them.

## Built on

The real assistant in this repository, unchanged. The arena only watches it. The Guards OFF switch lives in the arena alone: for one run it turns off two checks inside the arena's own process, and puts them back right after. The nine tests still pass.
