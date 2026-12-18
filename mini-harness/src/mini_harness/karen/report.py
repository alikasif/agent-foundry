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
