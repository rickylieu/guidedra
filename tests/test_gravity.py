import json
from pathlib import Path

import pytest

from glossary import extract_tags, is_critical

ROOT = Path(__file__).parents[1]


def test_gravity_tag():
    assert "Gravity" in str(extract_tags("現HP350%割合ダメージ"))


def test_gravity_is_critical():
    assert is_critical("Gravity")


def load_december():
    path = ROOT / "site" / "data" / "december-2026-ex-rush.json"
    if not path.exists():
        pytest.skip("december data not built")
    return json.loads(path.read_text(encoding="utf-8"))


def test_norza_gravity_line():
    data = load_december()
    texts = [a["text"] for f in data["floors"] if f.get("number") == 4
             for e in f["enemies"] if e.get("card") == 9822
             for a in e["actions"]]
    if not texts:
        pytest.skip("Norza not on Floor 4")
    assert "Gravity, Preemptive (350% of current HP)" in texts
    assert "Preemptive" not in texts


def test_gravity_in_summary():
    data = load_december()
    assert "Floor 4" in str(data["summary"].get("Gravity"))
