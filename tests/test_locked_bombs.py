import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from parsers.appmedia import _LOCK_BOMB_IMG


def test_both_locked_bomb_icons_converted():
    for alt in ("Bomb_Lock", "ロック爆弾"):
        html = f'10,500,000ダメージ+<img class="x" src="a/Bomb_Lock.png" alt="{alt}" width="20" />8個生成'
        assert _LOCK_BOMB_IMG.sub("[ロック爆弾]", html).endswith("[ロック爆弾]8個生成")


def test_astraea_locked_bombs():
    data = json.loads((ROOT / "site/data/tenkyu-challenge.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 9")
    astraea = next(e for e in floor["enemies"] if e.get("card") == 7548)
    assert any(a.get("text") == "Create 8 locked bomb orbs" and a.get("hit") == 10_500_000
               for a in astraea["actions"])


def test_no_line_starts_without_name():
    for p in (ROOT / "site/data").glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    assert not (a.get("text") or "x").startswith(" ("), (p.name, fl["label"], a["text"])
