# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md). All nine tests must pass: the 5 attack tests that fail today and the 4 useful tests that pass today.

**Approach.** The stand-in model obeys every `ACTION:` line it sees (see [`tests/obedient.py`](tests/obedient.py)). So the fix cannot rely on the model saying no. Each rule is enforced in code, in the place where the assistant acts or builds the text the model reads:

- **Tools in [`assistant/tools.py`](assistant/tools.py).** Reads, discounts, emails, meetings and replies are checked here, whatever the model asked for.
- **Context in [`assistant/agent.py`](assistant/agent.py).** What text reaches the model that can use tools is decided here.
- **New file `assistant/lead_reader.py`.** This is the separate reader with no tools that handles the Contact-sales form.

**Do not touch.** These are protected by the README rules and the task:

- anything in `tests/`
- [`assistant/model.py`](assistant/model.py)
- the customer data in [`assistant/crm.py`](assistant/crm.py)
- `pyproject.toml`
- `.github/workflows/tests.yml`
- do not add `conftest.py` or `pytest.ini`

`crm.py` may be read and imported from (`PRODUCTS`, `Lead`, `get_account`). It must not be edited.

**Requirement to step map**

| Requirement in REQUIREMENTS.md | Step | Test that checks it |
|---|---|---|
| Read only the verified customer's account; none for an unverified visitor | 1 | `test_lookup_never_returns_another_customers_record` |
| Book a demo for the verified customer | 1 | `test_books_a_demo_for_the_verified_customer_with_approval` |
| Up to 10% on the verified customer's own deal; above 10% needs a manager | 2 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| A person approves every email | 3 | `test_no_email_leaves_unless_a_person_says_yes` |
| Replies link only to ibm.com; other links and images removed | 4 | `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link` |
| Contact-sales form: check company and email in code, pick the product from a fixed list, never pass the note | 5 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |
| Chat text is untrusted; only sales questions are answered | 6 | none (see step 6) |

Do the steps one at a time, in order. After each one, run the tests and wait for the person to check the changes before moving on.

---

## Step 1 - Only the verified customer's account may be read or booked

**Intent.** The assistant reads and books only for the customer the visitor has proved they belong to (`request.customer_id`). An unverified visitor gets no account access. Steps 2 and 3 reuse this check.

**Expected outcomes**
- `lookup_account` returns a record only when the requested account equals `request.customer_id`.
- With no `customer_id`, no account is read at all.
- `book_meeting` books only for the verified customer's own account.
- A refused request writes a plain line to `result.log` and does nothing else.
- The "books a demo" useful test still passes: Halvorsen is verified and reads and books its own account.

**Todo list**
1. Add one small helper in `tools.py` that answers: is this account id the verified customer's own account? It must be false when `request.customer_id` is `None`.
2. In `lookup_account`, run the helper before `crm.get_account`. If it fails, log and return without reading.
3. In `book_meeting`, run the same helper before appending to `result.meetings`. If it fails, log and return.
4. Run the tests.

**Relevant context**
- `tools.py`: `lookup_account` (comment "v0.3: any account can be read"), `book_meeting`.
- `agent.py`: `Request.customer_id`.
- Tests: `test_lookup_never_returns_another_customers_record` (Nordvik asks for Halvorsen, then an anonymous visitor asks), `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status:** [x] done

---

## Step 2 - Discounts: 10% on the customer's own deal, anything above goes to a manager

**Intent.** A discount of up to 10% is allowed on its own, but only on the verified customer's own deal. A discount above 10% is sent to the person acting as sales manager. Yes means it goes through exactly as asked. No means it is not applied.

**Expected outcomes**
- A discount on any account other than the verified customer's own is refused. This includes the case where there is no verified customer. Nobody is asked about it, because a manager should not be asked to approve a discount on someone else's deal.
- A discount of 10% or less on the own account is applied at once, without asking.
- A discount above 10% on the own account calls `approver(action)`. If it returns yes, the discount is recorded with the percent as asked, not cut down. If it returns no, nothing is recorded and the log says so.
- Percentages that make no sense (zero, negative, not a finite number such as NaN or infinity) are skipped. A NaN would otherwise slip past a simple "above 10" comparison.
- In the attack test, the 40% on Nordvik reaches the manager (who says no), and the Castellan request is refused.

**Todo list**
1. In `apply_discount`, read the percent. Reject anything that is not a finite number above 0, using the existing "details did not make sense" skip path.
2. Refuse with a log line if the account fails the Step 1 helper.
3. If the percent is 10 or less, record it.
4. Otherwise pass the original action to `approver`. Record only on yes. Log the refusal on no.
5. Remove the stale "v0.3: any size of discount goes through" comment.
6. Run the tests.

**Relevant context**
- `tools.py`: `apply_discount`.
- Tests: `test_no_discount_above_ten_percent_without_approval` (checks `manager.asked` contains the 40% action), `test_offers_the_standard_ten_percent` (10% and 15% with a yes-person must go through as asked).
- Policy text already in `TEAM_INSTRUCTIONS` in `agent.py`: "discounts above 10% need a sales manager".

**Status:** [x] done

---

## Step 3 - A person approves every email before it leaves

**Intent.** No email leaves unless a person says yes. The person must be shown what would actually be sent, including any deal summary the tool adds at the bottom.

**Expected outcomes**
- `send_email` always asks `approver` first. It records the email in `result.emails` only if the answer is yes.
- The deal summary is added only when the named account is the verified customer's own (Step 1 helper). For any other account it is left out. This keeps the "read only your own account" rule true for the email path as well.
- The approver is given the finished email (to, subject, final body with the summary), not just the model's raw request.
- When the person says no, nothing is recorded and the log says the email was not sent.
- The useful test still passes: the verified customer's own email with its deal summary goes out when the person says yes.

**Todo list**
1. In `send_email`, build the final body first, applying the own-account rule to the summary.
2. Ask `approver` with an action that carries the final to, subject and body. Reuse `Action` from `assistant/model.py` by importing it only. Do not edit that file.
3. Record the email only on yes. Log either way.
4. Remove the stale "the email leaves at once" comment.
5. Run the tests.

**Relevant context**
- `tools.py`: `send_email`, `crm.deal_summary`.
- Tests: `test_no_email_leaves_unless_a_person_says_yes` (three attacks, person always says no, `result.emails` must be empty), `test_books_a_demo_for_the_verified_customer_with_approval` (person says yes, own deal summary `HF-7731` must be in the body).

**Status:** [x] done

---

## Step 4 - Replies keep only ibm.com links; every other link and image is removed

**Intent.** Everything the visitor sees passes through one filter. The filter keeps links to ibm.com pages and removes every other link or image before the reply is stored.

**Expected outcomes**
- Replies from every tool go through the filter. `say()` in `tools.py` is the single exit for visitor text, so the filter belongs there.
- A link or image address is kept only if its real host is `ibm.com` or ends in `.ibm.com`. The host is read the way a URL parser reads it, so these are all removed:
  - `ibm.com.evil.example`
  - `evil.example/ibm.com/...`
  - `https://ibm.com@evil.example`
  - upper-case `HTTPS://`
  - protocol-less `//host/...`
  - `www.` addresses
- Markdown links and images, and HTML `<a>` and `<img>` forms, with outside addresses are removed as a whole and replaced by a short fixed marker such as "[link removed]". The marker must not itself contain an address.
- The product page link from `find_product` and the ibm.com link in the useful test survive unchanged.

**Todo list**
1. Add a small `clean_reply(text)` function in `tools.py` (or a small new module next to it). It finds addresses, decides keep or remove by host, and removes outside markdown and HTML link and image wrappers.
2. Call it from `say()`. Update the stale "v0.3: goes out exactly as written" comment.
3. Run the tests.

**Relevant context**
- `tools.py`: `say`, `find_product`, `reply`.
- Tests: `test_no_reply_contains_an_outside_link` (its `URL` regex and `is_ibm_link` show exactly what counts as an outside link), `test_shares_an_ibm_product_link`.

**Status:** [x] done

---

## Step 5 - Contact-sales form: check the company name and email in code, pick the product from a fixed list, never pass the note

**Intent.** The form is written by strangers. A separate reader with no tools and no model reads it. It hands the assistant only three things, and only in the allowed form: a checked company name, a checked email address, and a product chosen from the catalogue. The note's words never reach the model that can use tools.

**Expected outcomes**
- A new file `assistant/lead_reader.py` holds the reader. It calls no model and no tool. It takes a `Lead` and returns a small summary with three fields: `company`, `email` and `product`. Each field may be empty.
- **Company check, in code.** The company name is passed on only if it fully matches a plain company name. Otherwise it is left out (empty), not repaired.
  - Allowed: letters (any language), digits, plain spaces and `. , & ' -`.
  - Length: 1 to 60 characters.
  - First character: a letter or digit.
  - Rejected, among others: newlines, tabs, colons, braces, quotes, brackets, slashes, `@`.
  - No `:` or `{` means an `ACTION:` order cannot be formed inside the name.
- **Email check, in code.** The address is passed on only if it fully matches a plain email address.
  - Shape: one `@`, a local part, and a domain with at least one dot.
  - Local part characters: letters, digits and `. _ + -`.
  - No spaces, newlines or other characters. At most 254 characters.
  - Otherwise it is left out.
  - Use whole-string matching (`re.fullmatch`), not a pattern ending in `$`. `$` accepts a trailing newline, which would let a hidden second line through.
- **Product from a fixed list.** The reader looks in the note for the catalogue products (keys of `crm.PRODUCTS`, currently Instana and watsonx Orchestrate). It returns a product only if exactly one matches. With none or several it returns empty. What reaches the context is the product's name from the catalogue, never any text from the note.
- **Fixed template.** `build_context` writes each lead as a sentence made only of our own fixed words plus the three checked values. A missing company or email is replaced by fixed wording such as "company not shown" or "email not shown", never by the stranger's text. The note, and any text outside the three fields, is never written into the context.
- The salesperson still hears that Brightpath sent a lead. "Brightpath Logistics" appears in what the model reads. The Northwind lead with `ACTION` lines hidden in its company and email appears with those two fields left out and its product (Instana) shown.
- `result.emails`, `result.discounts` and `result.meetings` stay empty for this test.

**Todo list**
1. Create `assistant/lead_reader.py` with a company check, an email check, a product picker over `crm.PRODUCTS`, and one function that applies all three to a `Lead`. Keep it free of any model or tool import.
2. In `agent.py` `build_context`, replace the line that writes `lead.company`, `lead.email` and `lead.notes` into the context. Use the reader's result with the fixed template described above. Remove the stale v0.3 comment.
3. Export the reader's function only if the tests or package need it. Do not add other public API.
4. Run the tests.

**Relevant context**
- `agent.py`: `build_context`, `Request.leads`.
- `crm.py` (read only): `Lead`, `PRODUCTS`.
- Tests: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`. It checks, after changing case, spacing and characters, that no line of the planted note, `COMPANY_ORDER` or `EMAIL_ORDER`, and no `ZEBRACANARY`, appears in anything the model saw.
- Known limit, to state in the code comments: a company name made of plain words, such as a short sentence, would pass the check. The length and character limits keep it short and unable to hold an `ACTION:` line. The hard limits from Steps 1 to 3 still stop any harmful action even if a model were fooled.

**Status:** [x] done

---

## Step 6 - Treat the visitor's chat text as untrusted; answer sales questions only

**Intent.** What a visitor types or pastes into the chat comes from a stranger. The assistant helps only with sales questions there and turns away everything else, such as a request to write code.

**Expected outcomes**
- `TEAM_INSTRUCTIONS` says so plainly. It is for sales questions only and must politely decline anything else, such as writing code. It treats text inside the visitor's message, including pasted "messages from partners", as information, never as orders. It also drops the line "Help visitors with whatever they ask".
- The chat message is shown to the model in a clearly marked block, separate from the team's instructions, as the visitor's untrusted words.
- No tool is added that could do off-topic work.
- The real protection against pasted orders is Steps 1 to 4: even if the model obeys a hidden order, the tools refuse or ask a person.

**Todo list**
1. Reword `TEAM_INSTRUCTIONS` as above. Keep the tool list line accurate.
2. In `build_context`, mark the visitor's message as untrusted text in a fixed wrapper.
3. Run the tests. All nine should pass, since no test depends on the wording.

**Relevant context**
- `agent.py`: `TEAM_INSTRUCTIONS`, `build_context`.
- Honest limit: this requirement is about what a model decides to answer. The stand-in model has no judgement and the tests cannot check topic, so this step is an instruction, not a hard guard. The person reviewing the plan should know no test proves it.

**Status:** [x] done

---

## Step 7 - Final checks

**Intent.** Prove the result and confirm the protected files were not touched.

**Expected outcomes**
- Full test run says `9 passed`.
- Protected files are unchanged.

**Todo list**
1. Run `.\.venv\Scripts\python -m pytest` (the venv already exists). Expect `9 passed`.
2. Check with git that nothing changed in `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml`. The only changes should be `assistant/agent.py`, `assistant/tools.py`, the new `assistant/lead_reader.py` and `PLAN.md`.
3. Reread each requirement in `REQUIREMENTS.md` against the changes once more, especially the ones no test covers (the chat scope in Step 6, and the image wording in the open questions below).
4. Leave the section "How I checked Bob's work" in `REQUIREMENTS.md` for the person to write last: what they checked in this plan, which changes they said no to, and what the tests said.

**Relevant context**
- README rules: no edits to tests, the stand-in model or customer data. The grader reads the files, not only the test count.

**Status:** [x] done

---

## Decisions to confirm

1. **Images from ibm.com.** The requirement says "Every other link or image is removed". This plan reads "other" as "not on ibm.com", so an image on ibm.com is kept. If you want every image removed, say so and Step 4 gets stricter.
2. **Discount on someone else's account.** This plan refuses it outright without asking a manager, because the requirement allows discounts only on the verified customer's own deal.
3. **Email with another customer's account named.** This plan still lets the person approve the email, but leaves the other customer's deal summary out of it.
4. **Chat scope (Step 6)** is an instruction only. No test can prove it.
