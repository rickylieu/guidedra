import json
from pathlib import Path

import pytest

import glossary
from glossary import extract_tags

ROOT = Path(__file__).resolve().parents[1]


def test_full_board_drops_board_and_orb_change(monkeypatch):
    monkeypatch.setattr(glossary, "_is_full_board_change", lambda text: True)
    tags = extract_tags("盤面を火と水ドロップに変化")
    assert "Full-board change" in tags
    assert "Board change" not in tags
    assert "Orb change" not in tags


def test_board_change_kept_without_full_board():
    tags = extract_tags("盤面を5×4マスにする")
    assert "Board change" in tags
    assert "Full-board change" not in tags


def test_orb_change_kept_without_full_board():
    tags = extract_tags("両端の列を闇ドロップに変化")
    assert "Orb change" in tags
    assert "Full-board change" not in tags


def debug_actions():
    for f in sorted((ROOT / "site/data").glob("*-debug.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl.get("enemies", []):
                for a in e.get("actions", []):
                    yield f.name, fl.get("label"), a


def test_built_data_has_no_overlap():
    bad = [(name, label, a.get("text")) for name, label, a in debug_actions()
           if "Full-board change" in a.get("tags", [])
           and _overlap(a.get("tags", []))]
    assert bad == []


def _overlap(tags):
    return bool({"Board change", "Orb change"} & set(tags))
