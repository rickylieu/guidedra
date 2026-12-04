import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from glossary import annotate_action  # noqa: E402


def _a(jp):
    return annotate_action({"text_jp": jp, "timing_jp": "通常行動①"})


@pytest.mark.parametrize("jp, want", [
    ("2ターン:3コンボ減算", "Reduce combos by 3 (2 turns)"),
    ("3コンボ減少:3ターン", "Reduce combos by 3 (3 turns)"),
    ("1ターン:左端縦1列ルーレット", "Roulette on leftmost column (1 turn)"),
    ("1ターン:右端縦1列ルーレット", "Roulette on rightmost column (1 turn)"),
    ("2ターン:1マスルーレット", "1 roulette orb (2 turns)"),
    ("左上にルーレット生成(2ターン)", "Roulette on top-left square (2 turns)"),
    ("4ターン:四隅[火][光][回復]ルーレット", "Roulette on 4 corners: Fire, Light, Heart (4 turns)"),
    ("最下段横1列にルーレットを生成:4ターン", "Roulette on bottom row (4 turns)"),
    ("ルーレットを2個生成:4ターン", "2 roulette orbs (4 turns)"),
    ("雲を最上段横1列に生成:1ターン", "Clouds on top row (1 turn)"),
    ("ランダム横1列に雲生成(1ターン)", "Clouds on a random row (1 turn)"),
    ("19,100,000ダメージ+1ターン:横1列雲", "Clouds on a row (1 turn)"),
    ("2✕2マスに雲生成(1ターン)", "2×2 clouds (1 turn)"),
    ("③3体の攻撃力激減(75%):1ターン", "ATK reduced by 75% on 3 team members (1 turn)"),
    ("1ターン:2体攻撃力激減(0.01倍)", "ATK reduced by 99% on 2 team members (1 turn)"),
    ("1ターン:チーム攻撃力激減(0.25倍)", "ATK reduced by 75% (1 turn)"),
    ("④2体を攻撃力激減(99%):1ターン", "ATK reduced by 99% on 2 team members (1 turn)"),
])
def test_wording(jp, want):
    assert _a(jp)["text"] == want


def test_leaders_target():
    assert "on both leaders" in _a("リダフレの攻撃力が激減:1ターン")["text"]


def test_cloud_row_keeps_hit():
    assert _a("19,100,000ダメージ+1ターン:横1列雲")["hit"] == 19_100_000


def _floor(slug, label):
    data = json.loads((ROOT / f"site/data/{slug}.json").read_text(encoding="utf-8"))
    return next(f for f in data["floors"] if f["label"] == label)


def _texts(slug, label):
    return {a.get("text") for e in _floor(slug, label)["enemies"] for a in e["actions"]}


def test_firebird_floor7_karkinos():
    crab = next(e for e in _floor("firebird", "Floor 7")["enemies"] if e.get("card") == 12249)
    texts = {a.get("text") for a in crab["actions"]}
    assert {"Roulette on rightmost column (1 turn)", "Reduce combos by 3 (2 turns)"} <= texts


def test_firebird_floor11_cloud_row():
    assert "Clouds on top row (1 turn)" in _texts("firebird", "Floor 11")


def test_tenkyu_floor15_atk_target():
    assert any("on 3 team members" in (t or "") for t in _texts("tenkyu-challenge", "Floor 15"))


def test_no_published_old_wording():
    for p in (ROOT / "site/data").glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    t = a.get("text") or ""
                    assert "All colors" not in t, (p.name, fl["label"], t)
                    assert "1 roulette orbs" not in t, (p.name, fl["label"], t)
                    assert not t.startswith("Combo reduction"), (p.name, fl["label"], t)


def test_no_circled_number_in_atk_target():
    import re
    for p in (ROOT / "site/data").glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    m = re.search(r"on (\d+) (?:random )?team members", a.get("text") or "")
                    assert not m or int(m.group(1)) <= 5, (p.name, fl["label"], a.get("text"))
