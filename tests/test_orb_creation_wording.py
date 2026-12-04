import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from glossary import annotate_action  # noqa: E402


def _text(jp):
    return annotate_action({"text_jp": jp, "timing_jp": "通常行動①"})


@pytest.mark.parametrize("jp, want", [
    ("19,100,000ダメージ+ドロップ2個弱化", "Create 2 weakened orbs"),
    ("弱体化ドロップを3個生成", "Create 3 weakened orbs"),
    ("ドロップ6個弱化", "Create 6 weakened orbs"),
    ("ドロップ6個トゲ", "Create 6 thorn orbs"),
    ("[爆弾]3個生成", "Create 3 bomb orbs"),
    ("爆弾ドロップを3個生成", "Create 3 bomb orbs"),
])
def test_created_orb_wording(jp, want):
    assert _text(jp)["text"] == want


def test_weakened_keeps_hit():
    assert _text("19,100,000ダメージ+ドロップ2個弱化")["hit"] == 19_100_000


def test_appmedia_bomb_icon_becomes_text():
    raw = ROOT / "raw/firebird/appmedia.html"
    if not raw.exists():
        pytest.skip("raw page not saved")
    from parsers import appmedia
    rec = appmedia.parse(raw.read_text(encoding="utf-8"))
    floor = next(f for f in rec["floors"] if str(f.get("number")) == "11")
    texts = [a.get("text_jp") for e in floor["enemies"] for a in e["actions"]]
    assert any("[爆弾]3個生成" in (t or "") for t in texts)


def test_firebird_floor11_brambell_normals():
    data = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 11")
    crab = next(e for e in floor["enemies"] if e.get("card") == 13485)
    texts = {a.get("text") for a in crab["actions"]}
    assert {"Create 3 bomb orbs", "Create 2 weakened orbs", "Create 2 thorn orbs"} <= texts


def test_no_published_old_orb_wording():
    bad = re.compile(r"Weaken \d+ orbs|Spawns \d+ Bomb orbs|Bombs, Spawns|^Weakened orbs$")
    for p in (ROOT / "site/data").glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    assert not bad.search(a.get("text") or ""), (p.name, fl["label"], a.get("text"))
