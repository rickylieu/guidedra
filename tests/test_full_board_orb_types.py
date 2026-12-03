import json
from pathlib import Path

import pytest

from glossary import extract_details, extract_tags

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("text,detail", [
    ("全ドロップを火と毒ドロップに変化", "Fire, Poison"),
    ("全ドロップを火と猛毒ドロップに変化", "Fire, Mortal poison"),
    ("全ドロップを火と爆弾ドロップに変化", "Fire, Bomb"),
    ("全ドロップを火とお邪魔ドロップに変化", "Fire, Jammer"),
])
def test_orb_type_folded_into_full_board(text, detail):
    assert extract_tags(text) == ["Full-board change"]
    assert extract_details(text) == [detail]


def test_poison_kept_when_not_a_board_color():
    tags = extract_tags("毒ドロップを5個生成")
    assert "Full-board change" not in tags


@pytest.mark.parametrize("text", [
    "11,160,000ダメージ+全ドロップ暗闇",
    "盤面を暗闇にする",
])
def test_whole_board_blind(text):
    tags = extract_tags(text)
    assert "Blind" in tags
    assert "Full-board change" not in tags
    details = extract_details(text)
    assert "Whole board" in details
    assert "Dark" not in details


def test_real_dark_full_board_still_dark():
    assert extract_tags("全ドロップを闇ドロップに変化") == ["Full-board change"]
    assert extract_details("全ドロップを闇ドロップに変化") == ["Dark"]


def test_built_full_board_lines_have_no_orb_type_or_blind_tags():
    bad = []
    for f in sorted((ROOT / "site/data").glob("*-debug.json")):
        for fl in json.loads(f.read_text(encoding="utf-8")).get("floors", []):
            for e in fl.get("enemies", []):
                for a in e.get("actions", []):
                    tags = set(a.get("tags", []))
                    if "Full-board change" in tags and tags & {"Poison", "Bombs", "Jammers", "Blind", "Super blind"}:
                        bad.append((f.name, fl.get("label"), a.get("text")))
    assert bad == []
