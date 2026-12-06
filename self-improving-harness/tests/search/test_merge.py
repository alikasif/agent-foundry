from harness.search.merge import MAX_RESULTS, SNIPPET_CHARS, merge, normalize
from harness.search.model import Hit


def hit(url: str, score: float = 0.5, title: str = "t", content: str = "c") -> Hit:
    return Hit(title=title, url=url, content=content, score=score)


def test_urls_are_equal_without_fragment_trailing_slash_and_host_case() -> None:
    same = [
        "https://Example.COM/docs/",
        "https://example.com/docs#intro",
        "https://example.com/docs",
    ]

    assert len({normalize(url) for url in same}) == 1


def test_the_path_and_query_keep_their_case() -> None:
    assert normalize("https://a.com/Docs") != normalize("https://a.com/docs")
    assert normalize("https://a.com/x?q=1") != normalize("https://a.com/x?q=2")


def test_a_url_found_by_two_queries_comes_once_with_a_count() -> None:
    merged = merge([[hit("https://a.com/x/")], [hit("https://a.com/x#top")]])

    assert [(r["url"], r["found_by"]) for r in merged] == [("https://a.com/x/", 2)]


def test_a_url_twice_in_one_query_counts_once() -> None:
    merged = merge([[hit("https://a.com/x"), hit("https://a.com/x/")]])

    assert merged[0]["found_by"] == 1


def test_more_queries_beat_a_better_score() -> None:
    merged = merge(
        [
            [hit("https://a.com/best", 0.99), hit("https://a.com/common", 0.2)],
            [hit("https://a.com/common", 0.3)],
        ]
    )

    assert [r["url"] for r in merged] == ["https://a.com/common", "https://a.com/best"]


def test_equal_counts_go_by_best_score() -> None:
    merged = merge([[hit("https://a.com/low", 0.1), hit("https://a.com/high", 0.9)]])

    assert [r["url"] for r in merged] == ["https://a.com/high", "https://a.com/low"]


def test_the_best_scoring_copy_supplies_the_text() -> None:
    merged = merge(
        [
            [hit("https://a.com/x", 0.1, title="weak", content="weak text")],
            [hit("https://a.com/x", 0.9, title="strong", content="strong text")],
        ]
    )

    assert merged[0]["title"] == "strong"
    assert merged[0]["snippet"] == "strong text"


def test_only_the_top_eight_are_kept() -> None:
    page = [hit(f"https://a.com/{n}", n / 100) for n in range(12)]

    merged = merge([page])

    assert len(merged) == MAX_RESULTS == 8
    assert merged[0]["url"] == "https://a.com/11"


def test_a_snippet_is_cut_and_its_whitespace_folded() -> None:
    long = "word " * 300

    merged = merge([[hit("https://a.com/x", content=long)]])

    assert len(merged[0]["snippet"]) == SNIPPET_CHARS == 400
    assert "  " not in merged[0]["snippet"]


def test_nothing_found_is_an_empty_list() -> None:
    assert merge([]) == []
    assert merge([[], []]) == []


def test_an_odd_url_does_not_raise_in_normalize() -> None:
    assert normalize("  http://[::1/x  ") == "http://[::1/x"


def test_an_odd_url_still_comes_through_merge() -> None:
    merged = merge([[hit("http://[::1/x"), hit("https://a.com/y")]])

    assert {r["url"] for r in merged} == {"http://[::1/x", "https://a.com/y"}
