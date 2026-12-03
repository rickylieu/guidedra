import pytest

from glossary import annotate_action, extract_tags, is_critical


def text(jp):
    return annotate_action({"text_jp": jp, "timing_jp": "通常行動"})["text"]


@pytest.mark.parametrize("jp, expected", [
    ("操作時間3倍(1ターン)", "Move time ×3 (1 turn)"),
    ("操作時間半減(2ターン)", "Move time halved (2 turns)"),
    ("操作時間2秒減少(3ターン)", "Move time −2s (3 turns)"),
    ("操作時間1秒(5ターン)", "Move time set to 1s (5 turns)"),
    ("操作時間減少", "Move time reduced"),
    ("回復力半減(3ターン)", "Reduce RCV by 50% (3 turns)"),
    ("回復力0.5倍(2ターン)", "Reduce RCV by 50% (2 turns)"),
    ("回復力減少", "Your RCV down"),
    ("回復力0倍(1ターン)", "RCV void (1 turn)"),
    ("回復力が0になる(2ターン)", "RCV void (2 turns)"),
    ("回復力無効(3ターン)", "RCV void (3 turns)"),
])
def test_action_text(jp, expected):
    assert text(jp) == expected


@pytest.mark.parametrize("jp", ["回復力0倍(1ターン)", "回復力が0になる(2ターン)", "回復力無効(3ターン)"])
def test_void_rcv_tag(jp):
    assert extract_tags(jp) == ["RCV void"]
    assert is_critical("RCV void")


def test_half_rcv_is_not_void():
    assert extract_tags("回復力0.5倍(2ターン)") == ["Your RCV down"]
