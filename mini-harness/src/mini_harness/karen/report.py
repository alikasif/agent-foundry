from typing import Literal

from pydantic import BaseModel, ValidationError


class Item(BaseModel):
    """One thing the work had to do, and what she found out about it."""

    requirement: str
    status: Literal["proven", "not_proven", "contradicted"]
    evidence: str


class Report(BaseModel):
    items: list[Item]
    unrequested: list[str] = []


def read_report(final: str | None) -> Report | None:
    """Her report from what she gave to FINAL, or None if there is none or it is
    not valid."""
    if final is None:
        return None
    try:
        return Report.model_validate_json(final)
    except ValidationError:
        return None


def is_proven(item: Item) -> bool:
    """Whether she proved it and said how."""
    return item.status == "proven" and bool(item.evidence.strip())


def is_go(report: Report) -> bool:
    """Whether the work passes: at least one item, and every item proven.

    What she found that nobody asked for is shown, but never decides.
    """
    return bool(report.items) and all(is_proven(item) for item in report.items)


def status_label(item: Item) -> str:
    """How an item that did not pass is called: its status, or that it has no
    evidence."""
    return "no evidence" if item.status == "proven" else item.status.replace("_", " ")


def findings(report: Report) -> str:
    """The message for the working model after a no, which says who it is from.

    The report must have an item that did not pass: a report with no items says
    nothing about the work, so it is not sent.
    """
    intro = (
        "This message is from Karen, the reviewer, not from the user. "
        "She checked your work on a copy of the workspace, and it did not pass."
    )
    parts = [intro]
    failed = [item for item in report.items if not is_proven(item)]
    lines = [
        f"- {status_label(item)}: {item.requirement}\n"
        f"  evidence: {item.evidence.strip() or '(none given)'}"
        for item in failed
    ]
    parts.append("Not passed:\n" + "\n".join(lines))
    if report.unrequested:
        asked = "\n".join(f"- {text}" for text in report.unrequested)
        parts.append(f"Changes nobody asked for:\n{asked}")
    parts.append(
        "Fix what is wrong, then answer the user's request again: it has not "
        "changed. If you think a finding is wrong, say why in your answer."
    )
    return "\n\n".join(parts)
