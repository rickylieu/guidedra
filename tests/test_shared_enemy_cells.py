import json
import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import merge  # noqa: E402
from parsers import appmedia, gamewith  # noqa: E402

SEVENS = {14121, 14122, 14123, 14124}


def _floor1(module, name):
    path = ROOT / "raw" / "firebird" / f"{name}.html"
    if not path.is_file():
        pytest.skip(f"{path} not saved")
    return module.parse(path.read_text(encoding="utf-8"))["floors"][0]


@pytest.mark.parametrize("module,name", [(gamewith, "gamewith"), (appmedia, "appmedia")])
def test_firebird_sevens_each_parsed(module, name):
    enemies = _floor1(module, name)["enemies"]
    cards = {e["card"] for e in enemies}
    assert SEVENS <= cards
    for enemy in enemies:
        if enemy["card"] in SEVENS:
            assert enemy["hp"] == 330_000_000_000
            assert any("77億" in a["text_jp"] for a in enemy["actions"])


def test_gamewith_hr_with_note_stays_one_enemy():
    cell = BeautifulSoup(
        '<td><img src="https://img.gamewith.jp/article_tools/pad/gacha/14122.png" alt="パズドラのハート7のトランプ兵">'
        "<br>HP:3300億<br>防御:10億<hr>注意書き</td>",
        "html.parser",
    ).find("td")
    enemies = gamewith._enemies(cell)
    assert len(enemies) == 1 and enemies[0]["card"] == 14122


def test_match_enemies_by_name_not_position():
    primary = [{"card": 1, "name_jp": "ハート5のトランプ兵"}, {"card": 2, "name_jp": "ハート7のトランプ兵"}]
    source = [{"card": None, "name_jp": "【ハート7】のトランプ兵"}, {"card": None, "name_jp": "【ハート5】のトランプ兵"}]
    matches, left_p, left_s = merge._match_enemies(primary, source)
    assert matches[0] is source[1] and matches[1] is source[0]
    assert not left_p and not left_s


def test_firebird_site_floor1_has_all_sevens():
    data = json.loads((ROOT / "site/data/firebird.json").read_text(encoding="utf-8"))
    enemies = data["floors"][0]["enemies"]
    assert len(enemies) == 8
    assert SEVENS <= {int(e["card"]) for e in enemies}


def test_match_enemies_position_with_different_names():
    primary = [{"card": 1, "name_jp": "試練ウルド"}, {"card": 2, "name_jp": "試練スクルド"}]
    source = [{"card": None, "name_jp": "過去の超越神・ウルド"}, {"card": None, "name_jp": "未来の超越神・スクルド"}]
    matches, left_p, left_s = merge._match_enemies(primary, source)
    assert matches[0] is source[0] and matches[1] is source[1]
    assert not left_p and not left_s


def test_match_full_names_by_suffix():
    primary = [{"card": 12243, "name_jp": "テミス"}, {"card": 12249, "name_jp": "カルキノス"}]
    source = [{"card": None, "name_jp": "蟹機帝・カルキノス"}, {"card": None, "name_jp": "正掟神・テミス"}]
    matches, left_p, left_s = merge._match_enemies(primary, source)
    assert matches[0] is source[1] and matches[1] is source[0]
    assert not left_p and not left_s


def test_firebird_floor7_karkinos_has_no_themis_lines():
    import json
    from pathlib import Path
    data = json.loads((Path(__file__).resolve().parents[1] / "site/data/firebird.json").read_text(encoding="utf-8"))
    floor = next(f for f in data["floors"] if f["label"] == "Floor 7")
    crab = next(e for e in floor["enemies"] if e.get("card") == 12249)
    assert not any(a.get("when") == "On super resolve" for a in crab["actions"])
