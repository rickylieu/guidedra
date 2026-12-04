import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _skill_plan_js import APP, _functions, _source

PRELUDE = (
    "const RESOLVE_TAGS = new Set(); const DEFAULT_TURNS_PER_FLOOR = 3;"
    " const MAX_TURNS_PER_FLOOR = 99; const MIN_TURNS_WITH_RESOLVE = 2;\n"
)


def _turns(floor, damage, multi):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    expr = f"buildTimeline([{json.dumps(floor)}], {damage}, null, {str(multi).lower()}).timeline.get(1).turns"
    js = PRELUDE + _functions("buildTimeline") + f"\nconsole.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


THREE = {"number": 1, "label": "Floor 1", "appear": 3, "tags": [], "enemies": [{"hp": 300e9}] * 3}


def test_multi_hit_one_shots_three_equal_enemies():
    assert _turns(THREE, 300e9, True) == 1


def test_single_target_still_sums_hp():
    assert _turns(THREE, 300e9, False) == 3


def test_multi_hit_uses_toughest_enemy():
    floor = {**THREE, "enemies": [{"hp": 300e9}, {"hp": 700e9}, {"hp": 100e9}]}
    assert _turns(floor, 300e9, True) == 3


def test_team_damage_counts_each_enemy_separately_when_multi_hit():
    body = _source("buildTimeline")
    assert "enemies.map((enemy) => floorTurns([enemy], team, absorb, MAX_TURNS_PER_FLOOR))" in body


def test_multi_hit_checkbox_defaults_on():
    assert 'window.localStorage.getItem(MULTI_HIT_KEY) !== "0"' in APP
    assert "buildTimeline(scenario.floors, averageDamage, team, multiHitInput.checked)" in APP


def test_firebird_floor_1_is_one_turn_at_330b():
    path = Path(__file__).resolve().parents[1] / "site" / "data" / "firebird.json"
    if not path.exists():
        pytest.skip("site data not built")
    floor = next(f for f in json.loads(path.read_text(encoding="utf-8"))["floors"] if f.get("number") == 1)
    assert _turns(floor, 330e9, True) == 1
