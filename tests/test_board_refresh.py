import pytest

from glossary import _TAG_PATTERNS


def tags_for(text):
    return [name for name, rx in _TAG_PATTERNS if rx.search(text)]


@pytest.mark.parametrize("text", [
    "19,000,000ダメージ+ドロップリフレッシュ",
    "ドロップリフレッシュ",
    "全ドロップを入れ替える",
    "盤面のドロップを入れ替える",
])
def test_refresh_is_board_refresh_not_orb_change(text):
    tags = tags_for(text)
    assert "Board refresh" in tags
    assert "Orb change" not in tags


@pytest.mark.parametrize("text", [
    "全ドロップを変化",
    "両端の列を闇ドロップに変化",
])
def test_true_orb_changes_stay_orb_change(text):
    tags = tags_for(text)
    assert "Orb change" in tags
    assert "Board refresh" not in tags


def test_color_change_is_not_board_refresh():
    assert "Board refresh" not in tags_for("光ドロップを闇ドロップに変化")
