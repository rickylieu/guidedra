import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _skill_plan_js import plan_line, tag_floor


def test_cleric_lists_colours_and_both_cooldown_floors():
    plan = {"title": "Cleric", "mechanics": ["Awoken bind", "Unmatchable"], "lasting": False, "details": True}
    line = plan_line(
        plan,
        [tag_floor(2, "Unmatchable", ["for 2 turns", "Wood, Heart"]), tag_floor(6, "Awoken bind", ["for 2 turns"])],
        [(2, 1, 3), (6, 7, 3)],
    )
    assert "First needed: Floor 2, turn 1 — Preemptive: Unmatchable (Wood, Heart)" in line
    assert (
        "Cooldown ≤ 6 turns [Floor 2, turn 1 — Preemptive: Unmatchable (Wood, Heart)"
        " | Floor 6, turn 1 — Preemptive: Awoken bind]"
    ) in line


def test_attribute_absorb_cooldown_lists_both_floors_colours():
    plan = {"title": "Attribute absorb skill", "mechanics": ["Attribute absorb"], "lasting": True, "colors": True}
    line = plan_line(
        plan,
        [tag_floor(10, "Attribute absorb", ["for 4 turns", "Light, Dark"]),
         tag_floor(12, "Attribute absorb", ["for 3 turns", "Fire, Dark"])],
        [(10, 1, 3), (12, 7, 3)],
    )
    assert "First needed: Floor 10, turn 1 — Preemptive: Light, Dark" in line
    assert "Longest effect: 3 turns" in line
    assert (
        "Cooldown ≤ 6 turns [Floor 10, turn 1 — Preemptive: Light, Dark"
        " | Floor 12, turn 1 — Preemptive: Fire, Dark]"
    ) in line
