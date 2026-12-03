import json
from pathlib import Path

from glossary import annotate_action, extract_details, extract_tags

ROOT = Path(__file__).resolve().parents[1]
GAMEWITH = "①最下段横1列を操作不可:1ターン 19,500,000ダメージ [闇]以外を破壊"
APPMEDIA = "19,500,000ダメージ+[火][水][木][光][回復]破壊"


def text_of(jp):
    return annotate_action({"timing_jp": "通常攻撃", "text_jp": jp})["text"]


def test_gamewith_except_dark():
    text = text_of(GAMEWITH)
    assert "Destroy all orbs except Dark" in text
    assert "Destroy dark orbs" not in text
    assert "Tape on bottom row" in text


def test_appmedia_five_colors_is_all_except_dark():
    assert "Destroy orbs" in extract_tags(APPMEDIA)
    assert "all except Dark" in extract_details(APPMEDIA)
    assert "Destroy all orbs except Dark" in text_of(APPMEDIA)


def test_appmedia_tape_location():
    assert "Bottom row" in extract_details("1ターン:最下段操作不可")
    assert "Tape on bottom row" in text_of("1ターン:最下段操作不可")


def test_plain_destroy_unchanged():
    assert "Destroy dark orbs" in text_of("[闇]を破壊")


def test_shield_and_part_break_not_destroy():
    for t in ("シールド破壊時", "全部位破壊時", "部位破壊時"):
        assert "Destroy orbs" not in extract_tags(t)


def test_firebird_floor13_built_text():
    d = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == "Floor 13")
    texts = [a["text"] for e in fl["enemies"] for a in e["actions"]]
    assert not any("Destroy dark orbs" in t for t in texts)
    assert any("Destroy all orbs except Dark" in t for t in texts)
    assert any("Tape on bottom row" in t for t in texts)
