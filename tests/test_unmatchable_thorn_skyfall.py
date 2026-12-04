import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from glossary import annotate_action  # noqa: E402


def _a(jp):
    return annotate_action({"text_jp": jp, "timing_jp": "先制"})


@pytest.mark.parametrize("jp, want", [
    ("ランダム1色が消せない:1ターン", "Unmatchable: 1 random color (1 turn)"),
    ("1ターン:ランダム1色消せない", "Unmatchable: 1 random color (1 turn)"),
    ("ランダム1色が消せなくなる(1ターン)", "Unmatchable: 1 random color (1 turn)"),
    ("ランダム2色が消せない:1ターン", "Unmatchable: 2 random colors (1 turn)"),
    ("[木][回復]が消せない:2ターン", "Unmatchable: Wood, Heart (2 turns)"),
    ("トゲドロップ目覚め:3ターン", "Thorn orbs skyfall (3 turns)"),
    ("3ターン:トゲ目覚め", "Thorn orbs skyfall (3 turns)"),
    ("3ターントゲドロップ目覚め", "Thorn orbs skyfall (3 turns)"),
    ("ドロップ6個トゲ", "Create 6 thorn orbs"),
    ("落ちコンしなくなる:3ターン", "No skyfall combos (3 turns)"),
    ("3ターン落ちコン無し", "No skyfall combos (3 turns)"),
    ("落ちコンなし(3ターン)", "No skyfall combos (3 turns)"),
])
def test_wording(jp, want):
    assert _a(jp)["text"] == want


def _texts(slug, label):
    data = json.loads((ROOT / f"site/data/{slug}.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == label)
    return {a.get("text") for e in floor["enemies"] for a in e["actions"]}


def test_firebird_floor2_heartia():
    texts = _texts("firebird", "Floor 2")
    assert "Unmatchable: 1 random color (1 turn)" in texts
    assert "Thorn orbs skyfall (3 turns)" in texts


def test_firebird_floor3_acepel():
    texts = _texts("firebird", "Floor 3")
    assert "No skyfall combos (3 turns)" in texts
    assert "Preemptive (3 turns)" not in texts
