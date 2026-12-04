import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _skill_plan_js import APP, _functions


def _block(start):
    i = APP.index(start)
    return APP[i: APP.index("\n];", i) + 3]


PLANS = APP[APP.index("const SKILL_PLANS"): APP.index("\n];", APP.index("const SPLIT_CLERIC_PLANS")) + 3]


def _node(js):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _misses(floors, spans, skills):
    timeline = "new Map(" + json.dumps([[n, {"start": s, "turns": t}] for n, s, t in spans]) + ")"
    js = PLANS + "\n" + _functions("simulateSkills") + (
        f"\nconsole.log(JSON.stringify(simulateSkills({json.dumps(floors)}, {timeline}, null, "
        f"{json.dumps(skills)}).map((m) => [m.turn, m.mechanic, m.floor.label, m.floorTurn, m.shortBy])));"
    )
    return _node(js)


def floor(number, *tags):
    return {
        "number": number,
        "label": f"Floor {number}",
        "tags": [{"name": t, "variants": [{"when": "Preemptive", "details": d}]} for t, d in tags],
        "enemies": [],
    }


def skill(name, mechanics, cooldown, lasts=1):
    return {"name": name, "mechanics": mechanics, "cooldown": cooldown, "lasts": lasts}


VOID2 = ("Damage void", ["for 2 turns", "2B or more"])
ABSORB2 = ("Damage absorb", ["for 2 turns", "2B or more"])
SPANS = [(1, 1, 2), (2, 3, 2)]


def test_void_not_ready_on_floor_2():
    floors = [floor(1, VOID2), floor(2, VOID2)]
    assert _misses(floors, SPANS, [skill("V", ["Damage void"], 3, 2)]) == [[3, "Damage void", "Floor 2", 1, 1]]


def test_two_void_skills_cover_both_floors():
    floors = [floor(1, VOID2), floor(2, VOID2)]
    skills = [skill("A", ["Damage void"], 3, 2), skill("B", ["Damage void"], 3, 2)]
    assert _misses(floors, SPANS, skills) == []


def test_combined_skill_covers_both_on_one_floor():
    floors = [floor(1, VOID2, ABSORB2)]
    assert _misses(floors, [(1, 1, 2)], [skill("C", ["Damage absorb", "Damage void"], 5, 2)]) == []


def test_combined_skill_cooldown_blocks_both():
    floors = [floor(1, VOID2), floor(2, ABSORB2)]
    skills = [skill("C", ["Damage absorb", "Damage void"], 5, 2)]
    assert _misses(floors, SPANS, skills) == [[3, "Damage absorb", "Floor 2", 1, 3]]


def test_tie_saves_the_combined_skill():
    floors = [floor(1, ("Damage void", ["for 1 turn", "2B or more"])), floor(2, ("Damage absorb", ["for 1 turn", "2B or more"]))]
    skills = [skill("A", ["Damage void"], 10), skill("B", ["Damage void", "Damage absorb"], 10)]
    assert _misses(floors, SPANS, skills) == []


def test_bind_clear_cooldown():
    floors = [floor(1, ("Awoken bind", ["for 1 turn"])), floor(2, ("Awoken bind", ["for 1 turn"]))]
    assert _misses(floors, SPANS, [skill("B", ["Awoken bind"], 3)]) == [[3, "Awoken bind", "Floor 2", 1, 1]]


def test_lasts_shows_only_with_absorb_or_void():
    js = _block("const SKILL_MECHANICS") + "\n" + _functions("skillLasting") + (
        '\nconsole.log(JSON.stringify([skillLasting({mechanics: ["Awoken bind", "Unmatchable"]}),'
        ' skillLasting({mechanics: ["Attribute absorb"]}), skillLasting({mechanics: []})]));'
    )
    assert _node(js) == [False, True, False]
    assert "lastsWrap.hidden = !skillLasting(skill);" in APP


def test_skill_rows_wired_in():
    assert 'SKILLS_KEY = "guidedra-skills"' in APP
    assert 'label: "Awoken bind clear"' in APP
    assert 'label: "Bind clear"' not in APP
    assert "SKILL_INPUTS" not in APP
    assert "withSkillCheck(\n          formatSkillPlanLine(" in APP
    assert "splitClericField,\n  skillInputsField,\n);" in APP
