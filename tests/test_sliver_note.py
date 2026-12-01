import json
import pathlib

import pytest

DATA = pathlib.Path("site/data/tenkyu-challenge.json")


def test_note_regex_keeps_sliver_line():
    from parsers.common import _ONE_SHOT_NOTE
    assert _ONE_SHOT_NOTE.search("HPミリ残し発狂あり")
    assert _ONE_SHOT_NOTE.search("ワンパン必須")
    assert not _ONE_SHOT_NOTE.search("B2,3,4で出現確認")


def test_glossary_tags_sliver_enrage():
    from glossary import extract_tags
    assert "Sliver-HP enrage" in str(extract_tags("HPミリ残し発狂あり"))


def test_floor4_has_sliver_enrage():
    if not DATA.exists():
        pytest.skip("tenkyu-challenge.json not built")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    floor4 = next(f for f in data["floors"] if f.get("number") == 4)
    assert "Sliver-HP enrage" in [t["name"] for t in floor4["tags"]]
