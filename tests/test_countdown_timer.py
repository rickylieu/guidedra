import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from glossary import annotate_action


def _ann(timing, text):
    return annotate_action({"timing_jp": timing, "text_jp": text, "order": None})


def _actions(slug, number, name_part):
    d = json.loads((ROOT / "site" / "data" / f"{slug}.json").read_text(encoding="utf-8"))
    for f in d["floors"]:
        if f.get("number") == number:
            for e in f.get("enemies", []):
                if name_part in e.get("name", ""):
                    return e.get("actions", [])
    return []


def test_turn_timer_amount_gamewith_and_altema():
    assert _ann("超根性発動時", "行動ターンが3→1に変化")["text"] == "Enemy turn timer changes from 3 to 1"
    assert _ann("超根性発動時", "行動ターン変化(3→1)")["text"] == "Enemy turn timer changes from 3 to 1"


def test_countdown_big_hit_after_preemptive_is_turn_4():
    a = _ann("", "3,2,1のカウントダウン後大ダメージ")
    assert a["tags"] == ["Countdown lethal"]
    assert a["text"] == "Big hit after a 3-turn countdown"
    assert a["when"] == "Turn 4"


def test_countdown_lethal_keeps_its_timing():
    a = _ann("超根性発動時", "3カウント後即死ダメージ")
    assert a["text"] == "Lethal hit after a 3-turn countdown"
    assert a["timing_kind"] == "on_super_resolve"
    assert _ann("", "以降3からのカウントダウン攻撃")["text"] == "Big hit after a 3-turn countdown"


def test_firebird_floor9_elizer_countdown():
    acts = _actions("firebird", 9, "Elizer")
    assert any(a.get("when") == "Turn 4" and a.get("text") == "Big hit after a 3-turn countdown" for a in acts)
    assert not any("Big hit / lethal" in (a.get("text") or "") for a in acts)


def test_tenkyu_floor12_skuld_turn_timer():
    acts = _actions("tenkyu-challenge", 12, "Skuld")
    assert any(a.get("text") == "Enemy turn timer changes from 3 to 1" for a in acts)


def test_tenkyu_floor12_skuld_countdown_from_altema():
    acts = _actions("tenkyu-challenge", 12, "Skuld")
    hits = [a for a in acts if a.get("text") == "Lethal hit after a 3-turn countdown"]
    assert len(hits) == 1
    assert hits[0].get("when") == "On super resolve"


def test_firebird_floor9_elizer_one_countdown():
    acts = _actions("firebird", 9, "Elizer")
    assert sum("countdown" in (a.get("text") or "") for a in acts) == 1
