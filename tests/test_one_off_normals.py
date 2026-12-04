import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from merge import _with_one_off_normals


def act(kind, when, text, hit=None):
    return {"timing_kind": kind, "when": when, "text": text, "hit": hit}


def test_normals_added_after_one_off_moves():
    pairs = [(act("first_action", "First action", "Normal attack", 10_500_000), "gamewith")]
    other = {"actions": [act("normal", "Normal action 1", "Create 8 bomb orbs", 10_500_000)]}
    out = _with_one_off_normals(list(pairs), [("appmedia", other)])
    assert len(out) == 2


def test_normal_group_already_listed_skipped():
    pairs = [(act("first_action", "First action", "Enemy attribute change"), "gamewith"),
             (act("first_action", "First action", "Normal attack", 10_500_000), "gamewith")]
    other = {"actions": [act("normal", "Normal action 1", "Enemy attribute change", 10_500_000)]}
    assert len(_with_one_off_normals(list(pairs), [("appmedia", other)])) == 2


def test_astraea_gets_8_orb_normal():
    data = json.loads((ROOT / "site/data/tenkyu-challenge.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 9")
    astraea = next(e for e in floor["enemies"] if e.get("card") == 7548)
    assert any(a.get("timing_kind") == "normal" and a.get("hit") == 10_500_000 and "8" in (a.get("text") or "")
               for a in astraea["actions"])
