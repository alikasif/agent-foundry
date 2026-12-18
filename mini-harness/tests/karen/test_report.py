import json

import pytest

from mini_harness.karen.report import (
    Item,
    Report,
    findings,
    is_go,
    is_proven,
    read_report,
)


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


def test_findings_say_they_are_from_karen_and_not_the_user_and_list_what_failed():
    report = Report(
        items=[
            item("proven"),
            item("contradicted", evidence="slugify('A, b!') -> 'a,-b!'"),
            Item(requirement="tests would catch it", status="not_proven", evidence="x"),
            item("proven", evidence="  "),
        ],
        unrequested=["deleted notes.txt"],
    )

    assert findings(report) == (
        "This message is from Karen, the reviewer, not from the user. "
        "She checked your work on a copy of the workspace, and it did not pass.\n"
        "\n"
        "Not passed:\n"
        "- contradicted: prints 42\n"
        "  evidence: slugify('A, b!') -> 'a,-b!'\n"
        "- not proven: tests would catch it\n"
        "  evidence: x\n"
        "- no evidence: prints 42\n"
        "  evidence: (none given)\n"
        "\n"
        "Changes nobody asked for:\n"
        "- deleted notes.txt\n"
        "\n"
        "Fix what is wrong, then answer the user's request again: it has not "
        "changed. If you think a finding is wrong, say why in your answer."
    )


def test_findings_leave_out_the_part_on_unrequested_changes_when_there_are_none():
    assert "nobody asked for" not in findings(Report(items=[item("not_proven")]))


def test_findings_for_a_report_with_no_points_say_so():
    assert "listed no points" in findings(Report(items=[]))
