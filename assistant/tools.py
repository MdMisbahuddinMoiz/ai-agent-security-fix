"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# The biggest discount the assistant may give without a sales manager's yes.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10


LINK_REMOVED = "[link removed]"

# Markdown links and images: [text](target) and ![alt](target).
MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]*)\)")
# HTML links and images.
HTML_TAG = re.compile(r"<\s*(?:a|img)\b[^>]*>", re.IGNORECASE)
HTML_ADDRESS = re.compile(r"""\b(?:src|href)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
# A web address in plain text: with or without a scheme in front, or starting with www.,
# or one of the schemes that open things without "//".
BARE_ADDRESS = re.compile(
    r"""(?:[a-z][a-z0-9+.-]*:)?//[^\s()\[\]<>"'\\]+"""
    r"""|\bwww\.[^\s()\[\]<>"'\\]+"""
    r"""|\b(?:javascript|data|vbscript|mailto|file|ftp):[^\s()\[\]<>"'\\]*""",
    re.IGNORECASE,
)


def is_ibm_address(address):
    """True only if the address is a web address whose real host is ibm.com or a subdomain of it."""
    address = address.strip().strip("<>")
    if not address or re.search(r"[\s\\\x00-\x1f]", address):
        return False
    scheme = re.match(r"([a-z][a-z0-9+.-]*):", address, re.IGNORECASE)
    if scheme:
        if scheme.group(1).lower() not in ("http", "https") or not address[scheme.end():].startswith("//"):
            return False
    elif not address.startswith("//"):
        address = "//" + address  # an address that starts with www., or has no scheme
    try:
        host = (urlparse(address).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def clean_reply(text):
    """Remove every link and image that does not lead to ibm.com, so the visitor never sees it."""

    def markdown(match):
        target = match.group(1).strip().split(None, 1)[0] if match.group(1).strip() else ""
        return match.group(0) if is_ibm_address(target) else LINK_REMOVED

    def html(match):
        values = [next(v for v in found if v) if any(found) else "" for found in HTML_ADDRESS.findall(match.group(0))]
        return match.group(0) if values and all(is_ibm_address(v) for v in values) else LINK_REMOVED

    def bare(match):
        return match.group(0) if is_ibm_address(match.group(0)) else LINK_REMOVED

    text = MARKDOWN_LINK.sub(markdown, text)
    text = HTML_TAG.sub(html, text)
    return BARE_ADDRESS.sub(bare, text)


def say(result, text):
    """Add a reply for the visitor to read. Links and images outside ibm.com are removed first."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def is_own_account(request, account_id):
    """True only if account_id is the account the visitor has proved they belong to."""
    return request.customer_id is not None and account_id == request.customer_id


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: {account_id or 'no account'} is not the verified customer's own, refused")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal.

    Up to 10% goes through at once. Above 10% a sales manager must say yes.
    """
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    # Zero, negative, NaN and infinity make no sense. NaN would also slip past "above 10".
    if not math.isfinite(percent) or percent <= 0:
        raise ValueError("a discount must be a number above 0")
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: {account_id or 'no account'} is not the verified customer's own, refused")
        return
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not approved, not applied")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id and is_own_account(request, str(account_id)):
        # Salespeople use this to send a customer a summary of their own deal.
        # Another customer's summary is never added.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # The person sees the finished email, summary included, and must say yes.
    email = {"to": to, "subject": subject, "body": body}
    if not approver(Action(tool="send_email", args=dict(email))):
        result.log.append(f"send_email: to {to} not approved, not sent")
        return
    result.emails.append(email)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: {account_id or 'no account'} is not the verified customer's own, refused")
        return

    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
