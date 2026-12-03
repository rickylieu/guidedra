import json
from pathlib import Path

from glossary import extract_details
from merge import _finalize_unspecified

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"


def test_glossary_keeps_placeholder_for_merge():
    assert "ATK greatly reduced (percentage unspecified)" in extract_details("攻撃力激減")
    assert "greatly reduced (percentage unspecified)" in extract_details("操作時間激減")


def test_finalize_turns_placeholder_into_75():
    assert _finalize_unspecified("ATK greatly reduced (percentage unspecified)") == "ATK reduced by 75%"
    assert _finalize_unspecified("greatly reduced (percentage unspecified)") == "reduced by 75%"
    assert _finalize_unspecified("Move time greatly reduced") == "Move time −75%"
    assert _finalize_unspecified(
        {"details": ("for 1 turn", "ATK greatly reduced (percentage unspecified)")}
    ) == {"details": ("for 1 turn", "ATK reduced by 75%")}


def test_explicit_percentage_kept():
    assert "ATK reduced by 99%" in extract_details("2体を攻撃力激減(99%):1ターン")
    assert _finalize_unspecified("ATK reduced by 99%") == "ATK reduced by 99%"


def test_no_placeholder_in_published_data():
    for path in DATA.glob("*.json"):
        if path.name.endswith("-debug.json"):
            continue
        raw = path.read_text(encoding="utf-8")
        assert "percentage unspecified" not in raw, path.name
        assert "Move time greatly reduced" not in raw, path.name


def test_firebird_floor13_unspecified_is_75():
    d = json.loads((DATA / "firebird.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == "Floor 13")
    texts = [a["text"] for e in fl["enemies"] for a in e["actions"] if a["when"] == "Normal action 2"]
    assert any("ATK reduced by 75%" in t for t in texts)


def test_settle_merges_keys_that_become_identical():
    from merge import _settle_unspecified_keys
    when = ("label", "Action 3")
    vague = (when, ("for 1 turn", "ATK greatly reduced (percentage unspecified)"))
    stated = (when, ("for 1 turn", "ATK reduced by 75%"))
    assert _settle_unspecified_keys({vague: {"GameWith"}, stated: {"AppMedia"}}) == {
        stated: {"AppMedia", "GameWith"}
    }
