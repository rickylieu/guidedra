import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
NAMES = set(re.findall(r"^function (\w+)\(", APP, re.M))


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


def plan_line(plan, floors, spans, colors=None):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    timeline = "new Map(" + json.dumps([[n, {"start": s, "turns": t}] for n, s, t in spans]) + ")"
    hit = "null" if colors is None else f"new Set({json.dumps(colors)})"
    expr = (
        f"flat(formatSkillPlanLine({json.dumps(plan)}, worstCaseSkillPlan([{{invadeFloor: null, floors: "
        f"{json.dumps(floors)}, timeline: {timeline}}}], {json.dumps(plan)}, {hit}), []))"
    )
    js = (
        _functions("formatSkillPlanLine", "worstCaseSkillPlan")
        + '\nconst flat = (items) => items.map((i) => i.text + (i.sub ? " [" + flat(i.sub) + "]" : "")).join(" | ");'
        + f"\nconsole.log(JSON.stringify({expr}));"
    )
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def tag_floor(number, tag, details):
    return {
        "number": number,
        "label": f"Floor {number}",
        "tags": [{"name": tag, "variants": [{"when": "Preemptive", "details": details}]}],
        "enemies": [],
    }
