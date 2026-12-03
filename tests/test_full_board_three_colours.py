import json
from pathlib import Path

from glossary import extract_tags, is_critical

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def test_three_colour_board_is_full_board_change():
    for text in ("盤面を[火][光][回復]に変化", "14,400,000ダメージ+全ドロップ[水][闇][回復]変化"):
        tags = extract_tags(text)
        assert "Full-board change" in tags, text
        assert "Board change" not in tags and "Orb change" not in tags, text
    assert is_critical("Full-board change")


def test_board_size_and_shuffle_are_not_full_board():
    assert "Full-board change" not in extract_tags("盤面を7×6マスにする(2ターン)")
    assert "Full-board change" not in extract_tags("全ドロップを入れ替える")


def test_tenkyu_floor12_preemptives_are_full_board():
    d = json.loads((DATA / "tenkyu-challenge.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == "Floor 12")
    pre = [a for e in fl["enemies"] for a in e["actions"]
           if a["when"] == "Preemptive" and "Heart" in a["text"]]
    assert len(pre) == 3
    assert all("Full-board change" in a["tags"] and "Board change" not in a["tags"] for a in pre)
