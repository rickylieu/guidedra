import json
from pathlib import Path

import pytest

from glossary import _TAG_PATTERNS

ROOT = Path(__file__).resolve().parents[1]


def tags_for(text):
    return [name for name, rx in _TAG_PATTERNS if rx.search(text)]


def test_orb_shuffle_is_orb_change():
    assert tags_for("盤面のドロップを入れ替える") == ["Board refresh"]


def test_attribute_change_is_enemy_attribute_change():
    assert "Enemy attribute change" in tags_for("③属性が変化 20,400,000ダメージ")


def test_orb_attribute_change_is_not_enemy_attribute_change():
    assert "Enemy attribute change" not in tags_for("ドロップの属性が変化")


def test_firebird_has_no_untranslated_lines():
    p = ROOT / "site/data/firebird-debug.json"
    if not p.exists():
        pytest.skip("firebird not built")
    d = json.loads(p.read_text(encoding="utf-8"))
    left = [a["untranslated_text_jp"]
            for f in d.get("floors", []) for e in f.get("enemies", [])
            for a in e.get("actions", []) if a.get("untranslated_text_jp")]
    assert left == []
