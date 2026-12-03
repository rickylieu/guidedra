import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"


def floor_tags(slug, label):
    d = json.loads((DATA / f"{slug}.json").read_text(encoding="utf-8"))
    fl = next(f for f in d["floors"] if f["label"] == label)
    return {t["name"]: t for t in fl.get("tags", [])}


def test_tag_variants_use_action_wording():
    tags = floor_tags("tenkyu-challenge", "Floor 2")
    assert tags["Damage void"]["variants"][0]["text"] == "Voids damage of 5B or more (10 turns)"
    assert tags["Status immunity"]["variants"][0]["text"] == "Status shield (10 turns)"
    tags = floor_tags("tenkyu-challenge", "Invade (Floor 6 or 8)")
    assert tags["Board change"]["variants"][0]["text"] == "5×4 board size change (3 turns)"


def test_no_tag_text_uses_old_turn_wording():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for t in fl.get("tags", []):
                for v in t.get("variants", []):
                    assert "(for " not in v.get("text", ""), (p.stem, fl["label"], v.get("text"))


def test_badges_use_plain_phrases():
    js = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    assert "function plainTagPhrases(tag)" in js
    assert "phrases.length ? phrases.join(\"; \")" in js


def test_preemptive_tag_has_no_phrase():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for t in fl.get("tags", []):
                if t["name"] == "Preemptive":
                    assert all("text" not in v for v in t.get("variants", [])), (p.stem, fl["label"])
