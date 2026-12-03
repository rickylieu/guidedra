import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def floor(label):
    d = json.loads((DATA / "quest-ex-rush-2026-11.json").read_text(encoding="utf-8"))
    return next(f for f in d["floors"] if f["label"] == label)


def test_poison_board_keeps_floor_poison_tag():
    for label in ("Floor 3", "Floor 6", "Floor 7"):
        fl = floor(label)
        assert "Poison" in {t["name"] for t in fl["tags"]}, label


def test_poison_board_action_line_has_no_poison_tag():
    fl = floor("Floor 3")
    boards = [a for e in fl["enemies"] for a in e["actions"] if "Full-board change" in a["tags"]]
    assert boards
    for a in boards:
        assert "Poison" not in a["tags"]
        assert a["text"].startswith("Full-board change")


def test_floor_orb_type_details_show_only_their_type():
    def tag(label, name):
        return next(x for x in floor(label)["tags"] if x["name"] == name)
    assert tag("Floor 3", "Poison")["details"] == ["Poison"]
    assert tag("Floor 6", "Poison")["details"] == ["Mortal poison"]
    assert tag("Floor 7", "Poison")["details"] == ["Mortal poison"]
    assert tag("Floor 7", "Jammers")["details"] == ["Jammer"]
    for label in ("Floor 3", "Floor 6", "Floor 7"):
        for v in tag(label, "Poison").get("variants", []):
            assert all("Dark" not in d for d in v["details"]), label


def test_non_full_board_orb_type_details_untouched():
    def tag(slug, label, name):
        d = json.loads((DATA / f"{slug}.json").read_text(encoding="utf-8"))
        fl = next(f for f in d["floors"] if f["label"] == label)
        return next(x for x in fl["tags"] if x["name"] == name)
    assert tag("tenkyu-challenge", "Floor 11", "Jammers")["details"] == ["for 4 turns, Jammer"]
    assert tag("firebird", "Floor 14", "Bombs")["details"] == ["Bomb, 8 orbs"]
    assert tag("firebird", "Floor 2", "Poison")["details"] == ["Poison"]
