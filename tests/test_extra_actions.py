import json
import pathlib

import pytest

from merge import _with_extra_actions

DATA = pathlib.Path("site/data/tenkyu-challenge.json")


def act(kind, when, text, hit=None):
    return {"timing_kind": kind, "when": when, "text": text, "hit": hit}


def test_adds_condition_primary_lacks():
    enemy = {"actions": [act("preemptive", "Preemptive", "Normal attack", 1)]}
    other = {"actions": [act("all_parts_break", "When all parts break", "Enrage: ATK ×1.3")]}
    pairs = _with_extra_actions(enemy, "gamewith", [("altema", other)])
    assert [(a["text"], s) for a, s in pairs][-1] == ("Enrage: ATK ×1.3", "altema")


def test_skips_condition_primary_has():
    enemy = {"actions": [act("on_super_resolve", "On super resolve", "Combo absorb")]}
    other = {"actions": [act("on_super_resolve", "On super resolve", "Roulette")]}
    assert len(_with_extra_actions(enemy, "gamewith", [("altema", other)])) == 1


def test_skips_same_move_under_other_timing():
    enemy = {"actions": [act("nth_action", "Action 2", "Damage void", None)]}
    other = {"actions": [act("hp_below", "Below 50% HP", "Damage void", None)]}
    assert len(_with_extra_actions(enemy, "gamewith", [("appmedia", other)])) == 1


def test_second_source_does_not_repeat_first():
    enemy = {"actions": []}
    a = {"actions": [act("remaining_eq", "When 1 remains", "Reduce ATK")]}
    b = {"actions": [act("remaining_eq", "When 1 remains", "Reduce ATK (by 99%)")]}
    pairs = _with_extra_actions(enemy, "gamewith", [("appmedia", a), ("altema", b)])
    assert [s for _, s in pairs] == ["appmedia"]


def enemy_actions(number, card):
    if not DATA.exists():
        pytest.skip("tenkyu-challenge.json not built")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f.get("number") == number)
    return next(e for e in floor["enemies"] if e["card"] == card)["actions"]


def test_floor15_all_parts_break():
    assert any("all parts" in a["when"].lower() for a in enemy_actions(15, 14019))


def test_floor10_cockatrice_last_one():
    assert any("remain" in a["when"] for a in enemy_actions(10, 790))


def test_floor1_harnis_enrages():
    assert any("Enrage" in a["text"] for a in enemy_actions(1, 4638))
