import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from glossary import extract_details

DATA = ROOT / "site/data"


def test_999_status_shield_kept():
    for jp in ("999ターン:状態異常無効", "状態異常無効:999ターン", "状態異常無効(999ターン)", "999ターン状態異常無効"):
        assert "for 999 turns" in extract_details(jp), jp


def test_999_attack_up_still_dropped():
    assert "for 999 turns" not in extract_details("999ターン:攻撃力が2倍")


def test_shield_hp_detail():
    assert "shield HP 300B" in extract_details("シールド(3000億)2つ生成")
    assert "shield HP 300B" in extract_details("シールド1枚生成(HP3000億)")
    assert not any(str(d).startswith("shield HP") for d in extract_details("シールド2枚生成(HP?億)"))


def _texts(slug, label, card):
    d = json.loads((DATA / f"{slug}.json").read_text(encoding="utf-8"))
    f = next(f for f in d["floors"] if f["label"] == label)
    e = next(e for e in f["enemies"] if e.get("card") == card)
    return [a.get("text") for a in e["actions"]]


def test_firebird_lines():
    f12 = _texts("firebird", "Floor 12", 10501)
    assert "Status shield (999 turns)" in f12
    assert "Super blind orbs skyfall (5 turns)" in f12
    assert "Fire orbs skyfall (10 turns)" in _texts("firebird", "Floor 14", 14130)
    assert "Generate 2 shields (300B HP each)" in _texts("firebird", "Floor 15", 14131)


def test_no_skyfall_increase_wording():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    assert "Skyfall increase" not in (a.get("text") or ""), (p.name, fl["label"], a.get("text"))
