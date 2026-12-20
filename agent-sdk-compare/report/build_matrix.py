"""Build report/matrix.md from each SDK's scorecard and feature LOC markers.

Run from any SDK folder: uv run python ../../report/build_matrix.py
"""

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEATURES: tuple[str, ...] = (
    "tools",
    "mcp",
    "multi_agent",
    "structured_output",
    "streaming",
    "hitl",
    "guardrails",
    "persistence",
    "memory",
    "tracing",
    "provider_swap",
    "testing",
    "deployment",
)
SUPPORT = {"native", "partial", "DIY"}
WORKS = {True: "✅", False: "❌", "n/a": "–"}
OPEN, CLOSE = "# feature: ", "# end feature"


def count_feature_loc(folder: Path) -> dict[str, int]:
    """Non-blank lines inside `# feature: <name>` ... `# end feature` markers."""
    counts: dict[str, int] = dict.fromkeys(FEATURES, 0)
    for path in sorted(folder.rglob("*.py")):
        current: str | None = None
        for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            where = f"{path.name}:{number}"
            if line.startswith(OPEN):
                current = _open_marker(line.removeprefix(OPEN), current, where)
            elif line == CLOSE:
                if current is None:
                    raise ValueError(f"{where}: end marker without a feature")
                current = None
            elif current and line:
                counts[current] += 1
        if current is not None:
            raise ValueError(f"{path.name}: feature '{current}' is never closed")
    return counts


def _open_marker(name: str, current: str | None, where: str) -> str:
    if current is not None:
        raise ValueError(f"{where}: '{name}' opened inside '{current}'")
    if name not in FEATURES:
        raise ValueError(f"{where}: unknown feature '{name}'")
    return name


def load_scorecard(path: Path) -> dict[str, dict[str, object]]:
    """The [features.<name>] tables, checked for allowed values."""
    features = tomllib.loads(path.read_text(encoding="utf-8")).get("features", {})
    for name, card in features.items():
        if name not in FEATURES or card.get("support") not in SUPPORT:
            raise ValueError(f"{path}: bad entry for '{name}'")
        if card.get("works") not in WORKS or card.get("friction") not in range(1, 6):
            raise ValueError(f"{path}: bad works/friction for '{name}'")
    return features


def cell(card: dict[str, object] | None, loc: int) -> str:
    """One matrix cell, e.g. `✅ DIY·12·f3`; `·` if not scored yet."""
    if card is None:
        return "·"
    works = WORKS[card["works"]]  # type-checked by load_scorecard
    return f"{works} {card['support']}·{loc}·f{card['friction']}"


def build(root: Path) -> str:
    """The whole matrix.md text."""
    header = "| SDK | agent LOC | " + " | ".join(FEATURES) + " |"
    lines = [
        "# Agent SDK comparison",
        "",
        "Cell = works (from the demo transcript) · support · feature LOC · "
        "friction 1 (easy) to 5 (fought it). `–` = not shown by the demo, "
        "scorecard note only. Agent LOC = all non-blank lines in the SDK's `src/`; "
        "feature LOC counts only code marked for that feature, not the shared loop.",
        "",
        header,
        "|" + "---|" * (len(FEATURES) + 2),
    ]
    for sdk_dir in sorted(p for p in (root / "sdks").iterdir() if p.is_dir()):
        lines.append(_row(root, sdk_dir))
    lines += ["", f"Logged spend: ${_logged_spend(root):.4f}", ""]
    return "\n".join(lines)


def _row(root: Path, sdk_dir: Path) -> str:
    sdk = sdk_dir.name
    scorecard = sdk_dir / "scorecard.toml"
    cards = load_scorecard(scorecard) if scorecard.exists() else {}
    loc = count_feature_loc(sdk_dir / "src")
    for name, lines in count_feature_loc(sdk_dir / "tests").items():
        loc[name] += lines
    demo = root / "report" / "demos" / f"{sdk}.md"
    label = f"[{sdk}](demos/{sdk}.md)" if demo.exists() else sdk
    cells = [cell(cards.get(name), loc[name]) for name in FEATURES]
    return f"| {label} | {_total_loc(sdk_dir / 'src')} | " + " | ".join(cells) + " |"


def _total_loc(folder: Path) -> int:
    return sum(
        1
        for path in folder.rglob("*.py")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )


def _logged_spend(root: Path) -> float:
    spend = root / "report" / "spend.jsonl"
    if not spend.exists():
        return 0.0
    lines = spend.read_text(encoding="utf-8").splitlines()
    return sum(json.loads(line)["usd"] for line in lines)


if __name__ == "__main__":
    out = ROOT / "report" / "matrix.md"
    out.write_text(build(ROOT), encoding="utf-8")
    print(f"Wrote {out}")
