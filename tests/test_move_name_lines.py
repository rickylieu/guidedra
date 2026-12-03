import json
from pathlib import Path

from glossary import annotate_action

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def name(action):
    return action["text"].split(" (")[0].strip()


def test_top_bottom_row_change_has_move_name():
    a = annotate_action({"timing_jp": "通常行動",
                         "text_jp": "②16,000,000ダメージ 最上段を[火]/最下段を[光]に変化", "order": 2})
    assert a["tags"]
    assert name(a)
    assert a["hit"] == 16_000_000


def test_hit_then_one_of_below_is_normal_attack():
    a = annotate_action({"timing_jp": "初回行動",
                         "text_jp": "29,700,000ダメージ(4.5倍時)+以下①~③いずれか使用", "order": 1})
    assert name(a) == "Normal attack"
    assert a["hit"] == 29_700_000


def test_no_published_line_without_move_name():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    assert name(a), (p.name, fl["label"], a["when"], a["text"])


def test_row_change_pairs_rows_with_colours():
    a = annotate_action({"timing_jp": "通常行動",
                         "text_jp": "②16,000,000ダメージ 最上段を[火]/最下段を[光]に変化", "order": 2})
    assert "Top row → Fire, Bottom row → Light" in a["details"]
    assert "Fire, Light" not in a["details"]
    assert a["text"].startswith("Orb change: Top row → Fire, Bottom row → Light")


def test_tenkyu_floor12_row_line():
    d = json.loads((DATA / "tenkyu-challenge.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == "Floor 12")
    texts = [a["text"] for e in fl["enemies"] for a in e["actions"] if a["hit"] == 16_000_000]
    assert texts and all("Top row → Fire, Bottom row → Light" in t for t in texts)
