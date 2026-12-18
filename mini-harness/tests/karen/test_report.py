import json

import pytest

from mini_harness.karen.report import Item, Report, is_go, is_proven, read_report


def item(status: str = "proven", evidence: str = "ran it, saw 42") -> Item:
    return Item.model_validate(
        {"requirement": "prints 42", "status": status, "evidence": evidence}
    )


def test_a_report_with_every_item_proven_and_evidenced_is_a_go():
    assert is_go(Report(items=[item(), item(evidence="the file, line 3")]))


def test_a_report_with_no_items_is_not_a_go():
    assert not is_go(Report(items=[]))


@pytest.mark.parametrize("status", ["not_proven", "contradicted"])
def test_one_item_that_is_not_proven_makes_it_no(status: str):
    assert not is_go(Report(items=[item(), item(status)]))


@pytest.mark.parametrize("evidence", ["", "   ", "\n\t"])
def test_a_proven_item_without_evidence_does_not_count(evidence: str):
    report = Report(items=[item(), item(evidence=evidence)])

    assert not is_proven(report.items[1])
    assert not is_go(report)


def test_unrequested_changes_never_decide():
    report = Report(items=[item()], unrequested=["also deleted notes.txt"])

    assert is_go(report)


def test_unrequested_changes_alone_are_not_a_go():
    assert not is_go(Report(items=[], unrequested=["touched a file"]))


def test_a_report_is_read_from_the_json_she_gave():
    final = json.dumps(
        {
            "items": [{"requirement": "r", "status": "contradicted", "evidence": "e"}],
            "unrequested": ["u"],
        }
    )

    report = read_report(final)

    assert report == Report(
        items=[Item(requirement="r", status="contradicted", evidence="e")],
        unrequested=["u"],
    )


def test_unrequested_may_be_left_out():
    report = read_report(json.dumps({"items": []}))

    assert report == Report(items=[], unrequested=[])


@pytest.mark.parametrize(
    "final",
    [
        None,
        "",
        "all good",
        "{not json",
        "[]",
        '{"unrequested": []}',
        '{"items": "none"}',
        '{"items": [{"requirement": "r", "status": "great", "evidence": "e"}]}',
        '{"items": [{"requirement": "r", "status": "proven"}]}',
        '{"items": [], "unrequested": null}',
    ],
)
def test_a_missing_or_malformed_report_is_none(final: str | None):
    assert read_report(final) is None
