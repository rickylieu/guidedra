import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _karkinos():
    data = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 7")
    return next(e for e in floor["enemies"] if e.get("card") == 12249)


def test_karkinos_has_no_shields_group():
    group = [a for a in _karkinos()["actions"] if a.get("when") == "When no shields remain"]
    texts = {a.get("text") for a in group}
    assert "Damage cap set to 2B on all team members (2 turns)" in texts
    assert "Roulette on leftmost column (1 turn)" in texts
    assert "3×3 clouds (1 turn)" in texts
    assert any(a.get("hit") == 16_000_000 for a in group)


def test_karkinos_group_not_doubled():
    group = [a for a in _karkinos()["actions"] if a.get("when") == "When no shields remain"]
    marks = [(a.get("text"), a.get("hit")) for a in group]
    assert len(marks) == len(set(marks))


def test_disputed_themis_group_not_added():
    data = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 7")
    whens = {a.get("when") for e in floor["enemies"] for a in e["actions"]}
    assert "On super resolve" not in whens


def test_group_with_a_new_move_is_added_whole():
    import sys
    sys.path.insert(0, str(ROOT))
    from merge import _with_extra_actions

    def act(kind, when, text, hit=None):
        return {"timing_kind": kind, "when": when, "text": text, "hit": hit}

    enemy = {"actions": [act("preemptive", "Preemptive", "Roulette on leftmost column (1 turn)"),
                         act("preemptive", "Preemptive", "Normal attack", 16_000_000)]}
    other = {"actions": [act("shield_break", "When no shields remain", "Damage cap set to 2B on all team members (2 turns)"),
                         act("shield_break", "When no shields remain", "Roulette on leftmost column (1 turn)"),
                         act("shield_break", "When no shields remain", "Normal attack", 16_000_000)]}
    pairs = _with_extra_actions(enemy, "gamewith", [("altema", other)])
    assert len(pairs) == 5


def test_hit_on_other_line_still_a_repeat():
    import sys
    sys.path.insert(0, str(ROOT))
    from merge import _with_extra_actions

    def act(kind, when, text, hit=None):
        return {"timing_kind": kind, "when": when, "text": text, "hit": hit}

    enemy = {"actions": [act("nth_action", "Action 2", "Voids damage of 5B or more (4 turns)"),
                         act("nth_action", "Action 2", "Normal attack", 10_605_000),
                         act("nth_action", "Action 2", "Full-board change: Fire, Light")]}
    other = {"actions": [act("hp_below", "Below 50% HP", "Voids damage of 5B or more (4 turns)"),
                         act("hp_below", "Below 50% HP", "Full-board change: Fire, Light", 10_605_000)]}
    assert len(_with_extra_actions(enemy, "gamewith", [("appmedia", other)])) == 3


def test_astraea_below_50_not_doubled():
    data = json.loads((ROOT / "site/data/tenkyu-challenge.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 9")
    astraea = next(e for e in floor["enemies"] if e.get("card") == 7548)
    assert not any(a.get("when") == "Below 50% HP" for a in astraea["actions"])


def test_tenkyu_parts_break_kept():
    data = json.loads((ROOT / "site/data/tenkyu-challenge.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 15")
    group = [a for e in floor["enemies"] for a in e["actions"] if a.get("when") == "When all parts break"]
    assert any(a.get("hit") == 20_000_000 for a in group)
