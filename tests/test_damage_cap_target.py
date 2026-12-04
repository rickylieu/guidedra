import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import glossary  # noqa: E402


def _line(jp):
    return glossary._compose_text(glossary.extract_tags(jp), glossary.extract_details(jp))


@pytest.mark.parametrize("jp,expected", [
    ("3体のダメージ上限値30億:3ターン", "Damage cap set to 3B on 3 team members (3 turns)"),
    ("3ターン味方3体のダメージ上限が30億", "Damage cap set to 3B on 3 team members (3 turns)"),
    ("ランダム3体のダメージ上限値30億(3ターン)", "Damage cap set to 3B on 3 random team members (3 turns)"),
    ("全員の上限値が20億:3ターン", "Damage cap set to 2B on all team members (3 turns)"),
    ("3ターン味方全体のダメージ上限が20億", "Damage cap set to 2B on all team members (3 turns)"),
    ("サブの上限値が20億:4ターン", "Damage cap set to 2B on subs (4 turns)"),
    ("ダメージ上限値20億(2ターン)", "Damage cap set to 2B (2 turns)"),
])
def test_damage_cap_target(jp, expected):
    assert _line(jp) == expected


def test_firebird_floor1_cap_names_target():
    data = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    texts = [a.get("text") or "" for e in data["floors"][0]["enemies"] for a in e["actions"]]
    assert any(t.startswith("Damage cap set to 3B on 3 team members") for t in texts)
