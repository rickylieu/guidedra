import json
from pathlib import Path

from parsers.gamewith import _split_combined_actions

ROOT = Path(__file__).resolve().parents[1]


def act(text, order=1):
    return {"timing_jp": "通常攻撃", "text_jp": text, "order": order}


def test_splits_effect_from_damage():
    out = _split_combined_actions([act("①最下段横1列を操作不可:1ターン 19,500,000ダメージ [闇]以外を破壊")])
    assert [a["text_jp"] for a in out] == [
        "①最下段横1列を操作不可:1ターン",
        "19,500,000ダメージ [闇]以外を破壊",
    ]
    assert all(a["order"] == 1 and a["timing_jp"] == "通常攻撃" for a in out)


def test_effect_then_damage_only():
    out = _split_combined_actions([act("①11コンボ以下吸収:1ターン 20,400,000ダメージ")])
    assert [a["text_jp"] for a in out] == ["①11コンボ以下吸収:1ターン", "20,400,000ダメージ"]


def test_single_move_untouched():
    one = act("19,500,000ダメージ")
    assert _split_combined_actions([one]) == [one]
    gravity = act("現HP300%割合ダメージ")
    assert _split_combined_actions([gravity]) == [gravity]


def test_firebird_floor13_action1_two_lines():
    d = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == "Floor 13")
    first = [a for e in fl["enemies"] for a in e["actions"] if a["when"] == "Normal action 1"]
    assert len(first) == 2
    tape, destroy = first
    assert "Tape" in tape["tags"] and tape["hit"] is None
    assert "Destroy orbs" in destroy["tags"] and destroy["hit"] == 19500000
