# Break-Me Arena

**A live attack lab for AI sales assistants.** It shows, one click at a time, what happens when a stranger tries to trick an AI agent into leaking data, sending email or giving away discounts, and which guard in the code stops it.

## Who it is for

- **Security and AI-platform teams** who have to tell leadership "our agent is safe" and need something better than a slide.
- **Sales-operations and compliance leaders** who must prove that a person approves every email and every large discount.
- **Teams that train people in AI security** and want a hands-on exercise instead of a lecture.

## What it is worth to them

- **Proof, not promises.** The worst-case model in this repo obeys every instruction it finds. If the guards hold against that model, they hold when a real model is tricked.
- **A leak in a real deal costs far more than the tool.** The demo data is a EUR 184,000 contract. One leaked renewal price or one wrongly emailed deal can cost a customer, or a fine.
- **Audit-ready by design.** Every action shows its verdict (allowed, cleaned, asked a person, blocked) and the plain-language reason.
- **Fast to adopt.** Runs on the Python standard library, so there is nothing to install and nothing to send to the cloud. It answers only on your own computer.

## What it shows

| Guard | What the stranger tries | What the page shows |
|---|---|---|
| Own account only | Read another customer's deal | BLOCKED, with the reason |
| Discount limit | 40% off "because the manager agreed" | The manager is asked. DENIED if no |
| Email approval | A hidden order inside a pasted message | The email waits for a person |
| Link filter | A tracking image and fake look-alike links | CLEANED. Only ibm.com stays |
| Form reader | Orders hidden in a company name, email and note | Each field marked PASSED or DROPPED, and the note never reaches the model |

## Run it

```
.\.venv\Scripts\python -m arena.server
```

Then open <http://127.0.0.1:8765>. For a terminal-only view, run `python -m arena.attacks`.

## Built on

The real assistant in this repository, unchanged. The arena only watches it. The nine tests still pass.
