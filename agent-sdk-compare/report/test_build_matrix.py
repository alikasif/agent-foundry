from pathlib import Path

import pytest
from build_matrix import cell, count_feature_loc, load_scorecard


def test_loc_counts_marked_lines(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text(
        "x = 1\n# feature: hitl\ny = 2\n\nz = 3\n# end feature\n", encoding="utf-8"
    )
    counts = count_feature_loc(tmp_path)
    assert counts["hitl"] == 2
    assert counts["tools"] == 0


def test_loc_rejects_nested_markers(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text(
        "# feature: hitl\n# feature: tools\n# end feature\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="opened inside"):
        count_feature_loc(tmp_path)


def test_scorecard_rejects_friction_6(tmp_path: Path) -> None:
    card = tmp_path / "scorecard.toml"
    card.write_text(
        '[features.hitl]\nworks = true\nsupport = "DIY"\nfriction = 6\nnote = ""\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="friction"):
        load_scorecard(card)


def test_unscored_feature_shows_dot() -> None:
    assert cell(None, 10) == "·"
    assert cell({"works": True, "support": "DIY", "friction": 3}, 12) == "✅ DIY·12·f3"
