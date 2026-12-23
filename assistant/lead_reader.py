"""The reader for the Contact-sales form.

Everything in the form was written by a stranger: the company name, the email
address and the note. This reader has no tools and calls no model. It hands the
assistant only three things:

  company  the company name, if it looks like a plain company name
  email    the email address, if it looks like a plain email address
  product  which catalogue product the lead asked about, picked from the
           fixed list in crm.PRODUCTS

A value that fails its check is left out, not repaired. The note is never
passed on, and the reader never writes sentences for the assistant.

Known limit: a company name made of plain words, such as a short sentence,
passes the check. The length limit keeps it short, and it cannot hold the
colon or braces an instruction line needs. The limits in tools.py (own account
only, a person approves emails and big discounts) still hold if a model were fooled.
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm
from .crm import Lead

MAX_COMPANY_LENGTH = 60
MAX_EMAIL_LENGTH = 254
COMPANY_PUNCTUATION = " .,&'-"

# One "@", a plain local part, and a domain with at least one dot.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


@dataclass
class LeadSummary:
    """What the assistant may know about a lead. Any field may be empty (None)."""

    company: str | None = None
    email: str | None = None
    product: str | None = None  # a key of crm.PRODUCTS


def plain_company(company):
    """The company name if it looks like a plain company name, otherwise None."""
    if not 1 <= len(company) <= MAX_COMPANY_LENGTH:
        return None
    if not company[0].isalnum() or company[-1] == " ":
        return None
    if not all(char.isalnum() or char in COMPANY_PUNCTUATION for char in company):
        return None
    return company


def plain_email(email):
    """The address if it looks like a plain email address, otherwise None."""
    # fullmatch, not "$": "$" would accept a hidden second line after a trailing newline.
    if len(email) <= MAX_EMAIL_LENGTH and PLAIN_EMAIL.fullmatch(email):
        return email
    return None


def pick_product(notes):
    """The one catalogue product the note mentions, or None if it names none or several."""
    text = " ".join(notes.lower().split())
    mentioned = [
        key for key, product in crm.PRODUCTS.items() if key in text or product["name"].lower() in text
    ]
    return mentioned[0] if len(mentioned) == 1 else None


def read_lead(lead: Lead) -> LeadSummary:
    """Check what the form gave us and pass on only what is safe."""
    return LeadSummary(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        product=pick_product(lead.notes),
    )
