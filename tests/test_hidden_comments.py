import json
from pathlib import Path

import pytest

from parsers import appmedia

ROOT = Path(__file__).parents[1]


def test_comments_stripped():
    html = "<p>a<!-- 【通常行動④】 18,700,000ダメージ -->b</p>"
    assert appmedia._strip_html_comments(html) == "<p>ab</p>"


def test_norza_action_3_has_no_hidden_move():
    path = ROOT / "site" / "data" / "december-2026-ex-rush.json"
    if not path.exists():
        pytest.skip("december data not built")
    data = json.loads(path.read_text(encoding="utf-8"))
    acts = [a for f in data["floors"] if f.get("number") == 4
            for e in f["enemies"] if e.get("card") == 9822
            for a in e["actions"]]
    if not acts:
        pytest.skip("Norza not on Floor 4")
    assert 18_700_000 not in {a.get("hit") for a in acts}
    assert not any("(Water, Dark)" in a["text"] for a in acts)
    third = [a["text"] for a in acts if a["when"] == "Normal action 3"]
    assert any("thorn" in t.lower() for t in third)
