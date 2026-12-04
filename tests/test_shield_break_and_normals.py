import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import glossary  # noqa: E402


def _enemy(slug, label, card):
    data = json.loads((ROOT / f"site/data/{slug}.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == label)
    return next(e for e in floor["enemies"] if e.get("card") == card)


def test_shield_break_timing():
    assert glossary.parse_timing("シールド破壊時") == {"kind": "shield_break", "label": "When no shields remain"}


def test_firebird_floor11_brambell_timings():
    whens = [a.get("when") for a in _enemy("firebird", "Floor 11", 13485)["actions"]]
    assert "Unknown timing" not in whens
    assert "When no shields remain" in whens
    assert any((w or "").startswith("Normal action") for w in whens)


def test_firebird_floor7_karkinos_turns():
    actions = _enemy("firebird", "Floor 7", 12249)["actions"]
    whens = {a.get("when") for a in actions}
    texts = {a.get("text") for a in actions}
    assert {"First action", "Turn 2", "Turn 3"} <= whens
    assert "Turn 4" not in whens
    assert {"Create 6 weakened orbs", "Create 6 thorn orbs"} <= texts
