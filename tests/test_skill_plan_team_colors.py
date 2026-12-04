import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _skill_plan_js import plan_line, tag_floor

ABSORB = {"title": "Attribute absorb skill", "mechanics": ["Attribute absorb"], "lasting": True, "colors": True}
UNMATCHABLE = {"title": "Cleric (Unmatchable)", "mechanics": ["Unmatchable"], "lasting": False, "details": True}
CLERIC = {"title": "Cleric", "mechanics": ["Awoken bind", "Unmatchable"], "lasting": False, "details": True}


def _line(plan, floors, colors):
    spans = [(f["number"], 1 + 6 * i, 3) for i, f in enumerate(floors)]
    return plan_line(plan, floors, spans, colors)


ABSORB_FLOORS = [
    tag_floor(10, "Attribute absorb", ["for 4 turns", "Light, Dark"]),
    tag_floor(12, "Attribute absorb", ["for 3 turns", "Fire, Dark"]),
]


def test_no_colours_entered_counts_every_absorb():
    assert "Cooldown ≤ 6 turns" in _line(ABSORB, ABSORB_FLOORS, None)


def test_absorb_counts_only_moves_that_hit_team_colours():
    line = _line(ABSORB, ABSORB_FLOORS, ["Light", "Water"])
    assert "First needed: Floor 10" in line
    assert "Needed once" in line
    assert _line(ABSORB, ABSORB_FLOORS, ["Water"]) == "Not needed"


def test_unmatchable_ignores_colours_team_does_not_use():
    floors = [tag_floor(2, "Unmatchable", ["for 2 turns", "Wood, Heart"])]
    assert _line(UNMATCHABLE, floors, ["Light"]) == "Not needed"
    assert "Wood, Heart" in _line(UNMATCHABLE, floors, ["Wood"])


def test_random_colour_always_counts():
    floors = [tag_floor(2, "Unmatchable", ["for 1 turn", "1 random color"])]
    assert "First needed: Floor 2" in _line(UNMATCHABLE, floors, ["Light"])


def test_awoken_bind_unaffected_by_team_colours():
    floors = [
        tag_floor(2, "Unmatchable", ["for 2 turns", "Wood, Heart"]),
        tag_floor(6, "Awoken bind", ["for 2 turns"]),
    ]
    line = _line(CLERIC, floors, ["Light"])
    assert "First needed: Floor 6" in line and "Unmatchable" not in line
