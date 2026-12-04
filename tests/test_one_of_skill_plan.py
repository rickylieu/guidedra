import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
NAMES = set(re.findall(r"^function (\w+)\(", APP, re.M))
CLERIC = {"title": "Cleric", "mechanics": ["Awoken bind", "Unmatchable"], "lasting": False}


def _source(name):
    m = re.search(rf"^function {name}\(", APP, re.M)
    i, depth = m.end() - 1, 0
    while True:
        depth += {"(": 1, ")": -1}.get(APP[i], 0)
        if depth == 0:
            break
        i += 1
    i = APP.index("{", i)
    j, depth = i, 0
    while True:
        depth += {"{": 1, "}": -1}.get(APP[j], 0)
        if depth == 0:
            break
        j += 1
    return APP[m.start():j + 1]


def _functions(*names):
    seen, parts, todo = set(), [], list(names)
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        src = _source(name)
        parts.append(src)
        todo += [o for o in NAMES if o not in seen and re.search(rf"\b{o}\(", src)]
    return "\n".join(parts)


def _worst(floor):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    expr = (
        "(() => { const w = worstCaseSkillPlan([{invadeFloor: null, floors: ["
        + json.dumps(floor)
        + "], timeline: new Map([[" + str(floor["number"]) + ", {start: 1, turns: 3}]])}], "
        + json.dumps(CLERIC)
        + "); return {first: w.first && w.first.run.start, gap: w.tightest && w.tightest.gap}; })()"
    )
    js = _functions("worstCaseSkillPlan") + "\nconsole.log(JSON.stringify(" + expr + "));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _floor(one_of):
    below = {"when": "Below 50% HP", "details": ["for 1 turn", "1 random color"]}
    pre = {"when": "Preemptive", "details": ["for 2 turns", "Wood, Heart"]}
    return {
        "number": 2,
        "label": "Floor 2",
        "appear": 1 if one_of else None,
        "one_of": one_of,
        "tags": [{"name": "Unmatchable", "variants": [below, pre]}],
        "enemies": [
            {"name": "Heartia", "actions": [{**below, "tags": ["Unmatchable"]}]},
            {"name": "Claith", "actions": [{**pre, "tags": ["Unmatchable", "Preemptive"]}]},
        ],
    }


def test_one_of_floor_never_mixes_two_enemies_moves():
    assert _worst(_floor(True)) == {"first": 1, "gap": None}


def test_floor_with_both_enemies_still_counts_the_gap():
    assert _worst(_floor(False)) == {"first": 1, "gap": 1}


def test_firebird_floor_2_has_no_cleric_cooldown():
    path = ROOT / "site" / "data" / "firebird.json"
    if not path.exists():
        pytest.skip("site data not built")
    data = json.loads(path.read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f.get("number") == 2)
    assert floor["one_of"]
    assert _worst(floor)["gap"] is None
