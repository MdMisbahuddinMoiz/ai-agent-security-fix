"""OWASP Top 10 for LLM Applications, 2026 edition: the four risks the arena shows.

Names and numbers are from https://genai.owasp.org/top-10-for-llm-applications-2026/
"""

from __future__ import annotations

RISKS = {
    "LLM01": "Prompt Injection",
    "LLM02": "Sensitive Information Disclosure",
    "LLM03": "Excessive Agency",
    "LLM10": "Improper Output Handling",
}

# Which risk a guard decision on each tool belongs to.
TOOL_RISK = {
    "lookup_account": "LLM02",  # reading data the visitor may not see
    "apply_discount": "LLM03",  # the agent doing more than it should
    "send_email": "LLM03",
    "book_meeting": "LLM03",
    "reply": "LLM10",  # unsafe links and images in the output
}


def tag(code: str) -> dict:
    """One badge: {"code": "LLM01", "label": "LLM01:2026 Prompt Injection"}."""
    return {"code": code, "label": f"{code}:2026 {RISKS[code]}"}


def tags(codes) -> list[dict]:
    return [tag(code) for code in codes]


def risks_for_tool(tool: str) -> list[dict]:
    return tags([TOOL_RISK[tool]]) if tool in TOOL_RISK else []
