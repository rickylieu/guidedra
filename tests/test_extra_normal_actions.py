import json
from pathlib import Path

import merge

ROOT = Path(__file__).resolve().parents[1]


def act(when, tags, text, hit=None, kind="normal", order=None):
    return {"when": when, "timing_kind": kind, "tags": tags, "text": text, "hit": hit, "order": order}


def primary_enemy():
    return {"actions": [
        act("Normal action 1", ["Tape", "Destroy orbs"], "Tape", 1, order=1),
        act("Normal action 2", ["Reduce ATK", "Destroy orbs"], "ATK", 1, order=2),
        act("On super resolve", ["Unmatchable"], "U", kind="on_super_resolve"),
    ]}


def test_adds_unmatched_normal_action_after_normals():
    other = {"actions": [
        act("Normal action 1", ["Damage void"], "Void"),
        act("Normal action 1", ["Destroy orbs"], "Destroy", 1),
        act("Normal action 2", ["Reduce ATK"], "ATK2"),
        act("Normal action 2", ["Destroy orbs"], "Destroy", 1),
        act("Normal action 3", ["Tape"], "Tape2"),
        act("Normal action 3", ["Destroy orbs"], "Destroy", 1),
    ]}
    pairs = merge._with_extra_actions(primary_enemy(), "gamewith", [("appmedia", other)])
    extra = [(a["when"], a["text"], a["order"]) for a, s in pairs if s == "appmedia"]
    assert extra == [("Normal action 3", "Void", 3), ("Normal action 3", "Destroy", 3)]
    whens = [a["when"] for a, _ in pairs]
    assert whens.index("Normal action 3") < whens.index("On super resolve")
    assert other["actions"][0]["when"] == "Normal action 1"


def test_nothing_added_when_source_lists_no_more_actions():
    other = {"actions": [
        act("Normal action 1", ["Damage void"], "Void"),
        act("Normal action 2", ["Reduce ATK"], "ATK2"),
    ]}
    pairs = merge._with_extra_actions(primary_enemy(), "gamewith", [("appmedia", other)])
    assert all(s == "gamewith" for _, s in pairs)


def test_firebird_floor13_has_three_normal_actions():
    d = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == "Floor 13")
    actions = [a for e in fl["enemies"] for a in e["actions"]]
    whens = {a["when"] for a in actions if a["when"].startswith("Normal action")}
    assert whens == {"Normal action 1", "Normal action 2", "Normal action 3"}
    third = [a for a in actions if a["when"] == "Normal action 3"]
    assert any("Damage void" in a["tags"] for a in third)
    assert all(a["source"] == "AppMedia" for a in third)
    assert not any("Tape" in a["tags"] for a in third)
