import json
from pathlib import Path

from merge import _refine_action

DATA = Path(__file__).resolve().parents[1] / "site" / "data"
VAGUE = "ATK greatly reduced (percentage unspecified)"


def line(details, hit=None, when="On super resolve", kind="on_super_resolve", tags=("Reduce ATK",)):
    return {"when": when, "timing_kind": kind, "tags": list(tags), "hit": hit,
            "details": list(details), "text": "Reduce ATK (" + " - ".join(details) + ")"}


def site(*actions):
    return {"actions": list(actions)}


def test_unspecified_takes_stated_number():
    out = _refine_action(line(["for 2 turns", VAGUE]), 1,
                         [("AppMedia", site(line(["for 2 turns", "ATK reduced by 80%"])))])
    assert out["details"] == ["for 2 turns", "ATK reduced by 80%"]
    assert out["text"] == "Reduce ATK (for 2 turns - ATK reduced by 80%)"


def test_two_different_numbers_leave_line_alone():
    mine = line(["for 2 turns", VAGUE])
    out = _refine_action(mine, 1, [
        ("AppMedia", site(line(["for 2 turns", "ATK reduced by 80%"]))),
        ("Altema", site(line(["for 2 turns", "ATK reduced by 90%"]))),
    ])
    assert out is mine


def test_extra_details_are_filled():
    out = _refine_action(line(["for 2 turns"], tags=("Bind",)), 1,
                         [("Game8", site(line(["for 2 turns", "Fire"], tags=("Bind",))))])
    assert out["details"] == ["for 2 turns", "Fire"]


def test_different_hit_or_timing_is_not_the_same_move():
    mine = line(["for 2 turns", VAGUE], hit=1000)
    assert _refine_action(mine, 1, [("AppMedia", site(line(["for 2 turns", "ATK reduced by 80%"], hit=2000)))]) is mine
    mine = line(["for 2 turns", VAGUE])
    other = line(["for 2 turns", "ATK reduced by 80%"], when="Preemptive", kind="preemptive")
    assert _refine_action(mine, 1, [("AppMedia", site(other))]) is mine


def test_conflicting_detail_is_not_a_refinement():
    mine = line(["for 2 turns", "Fire"], tags=("Bind",))
    assert _refine_action(mine, 1, [("Game8", site(line(["for 3 turns", "Fire"], tags=("Bind",))))]) is mine


def test_tenkyu_floor12_action_line_is_80():
    d = json.loads((DATA / "tenkyu-challenge.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == "Floor 12")
    texts = [a["text"] for e in fl["enemies"] for a in e["actions"] if "Reduce ATK" in a["tags"]]
    assert texts and all("ATK reduced by 80%" in t for t in texts)


def test_normal_attack_not_replaced_by_other_move():
    mine = {"when": "Preemptive", "timing_kind": "preemptive", "tags": [], "hit": None,
            "details": [], "text": "Normal attack"}
    other = {"when": "Preemptive", "timing_kind": "preemptive", "tags": [], "hit": None,
             "details": ["Fire, Light"], "text": " (Fire, Light)"}
    assert _refine_action(mine, 1, [("AppMedia", site(other))]) is mine


def test_shield_never_takes_orb_count():
    mine = {"when": "Preemptive", "timing_kind": "preemptive", "tags": ["Generate shield", "Preemptive"],
            "hit": None, "details": [], "text": "Generate 1 shield, Preemptive"}
    other = dict(mine, details=["1 orbs"], text="Generate 1 shield, Preemptive (1 orbs)")
    assert _refine_action(mine, 1, [("AppMedia", site(other))]) is mine


def test_same_move_gains_missing_duration():
    mine = {"when": "Preemptive", "timing_kind": "preemptive", "tags": ["Status immunity", "Preemptive"],
            "hit": None, "details": [], "text": "Status immunity, Preemptive"}
    other = dict(mine, details=["for 10 turns"], text="Status immunity, Preemptive (for 10 turns)")
    assert _refine_action(mine, 1, [("AppMedia", site(other))])["text"] == "Status immunity, Preemptive (for 10 turns)"


def test_no_published_shield_line_has_orb_count():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    if any("shield" in tg.lower() for tg in a["tags"]):
                        assert " orbs" not in a["text"], (p.name, fl["label"], a["text"])
