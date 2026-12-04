"""Parser for saved AppMedia dungeon guides."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup, Tag

from glossary import parse_japanese_number
from parsers.common import (
    actions_from_cell,
    cell_events,
    cell_text,
    clean_monster_name,
    image_alt,
    image_card_number,
    image_url,
    invade_floors,
    is_floor_label,
    make_floor,
    must_counter_lists,
    parse_dungeon_name,
    parse_html,
)


EXPECTED_HEADER = "階層 | 出現 | 特性/ギミック"
_RULE_LINE = re.compile(r"^(?:超重力|超高度|制限時間|ノーコン)")


def _floor_table(soup: BeautifulSoup) -> Tag:
    for table in soup.find_all("table"):
        first_row = table.find("tr")
        if not first_row:
            continue
        headers = [
            cell_text(cell)
            for cell in first_row.find_all(["th", "td"], recursive=False)
        ]
        if headers == ["階層", "出現", "特性/ギミック"]:
            return table
    raise ValueError(f"appmedia: floor table header not found: {EXPECTED_HEADER}")


def _images(cell: Tag) -> list[Tag]:
    result: list[Tag] = []
    seen: set[tuple[str, str]] = set()
    for img in cell.find_all("img"):
        if img.find_parent("noscript"):
            continue
        url = image_url(img)
        if not url:
            continue
        identity = (url, image_alt(img))
        if identity in seen:
            continue
        seen.add(identity)
        result.append(img)
    return result


def _enemy(cell: Tag) -> dict[str, Any]:
    images = _images(cell)
    monster_image = next((img for img in images if image_card_number(img) is not None), None)
    if monster_image is None:
        monster_image = next(
            (
                img
                for img in images
                if image_alt(img) and not image_alt(img).endswith("タイプ")
            ),
            None,
        )

    text = cell_text(cell)
    main_text = text.split("【", 1)[0]
    hp = _parse_stat(main_text, "HP")
    defense = _parse_stat(main_text, "防御")
    parts = []
    for match in re.finditer(r"【([^】]+)】\s*HP\s*[:：]?\s*([\d,.]+(?:兆|億|万)?)", text):
        part_hp = parse_japanese_number(match.group(2))
        if part_hp is not None:
            parts.append({"name_jp": match.group(1).strip(), "hp": part_hp})

    name = clean_monster_name(image_alt(monster_image)) if monster_image else ""
    return {
        "card": image_card_number(monster_image) if monster_image else None,
        "name_jp": name,
        "hp": hp,
        "defense": defense,
        "parts": parts,
        "traits_jp": [],
        "actions": [],
    }


def _parse_stat(text: str, label: str) -> int | None:
    match = re.search(rf"{label}\s*[:：]?\s*([\d,.]+(?:兆|億|万)?)", text)
    return parse_japanese_number(match.group(1)) if match else None


def _cell_lines(cell: Tag) -> list[str]:
    return [text for kind, text in cell_events(cell) if kind in {"text", "text_indent"}]


def _first_int(value: str) -> int | None:
    match = re.search(r"\d+", value.replace(",", ""))
    return int(match.group()) if match else None


def _basic_info(soup: BeautifulSoup) -> dict[str, Any]:
    """Read バトル数, スタミナ and ルール from label | value cell pairs."""
    battles: int | None = None
    stamina: int | None = None
    lines: list[str] = []
    for table in soup.find_all("table"):
        for row in table.find_all("tr"):
            cells = row.find_all(["th", "td"], recursive=False)
            for label_cell, value_cell in zip(cells, cells[1:]):
                label = cell_text(label_cell)
                if not label or len(label) > 10:
                    continue
                value = cell_text(value_cell)
                if battles is None and label == "バトル数":
                    battles = _first_int(value)
                elif stamina is None and label.endswith("スタミナ"):
                    stamina = _first_int(value)
                elif not lines and "ルール" in label:
                    lines = _cell_lines(value_cell)

    if not lines:
        for cell in soup.find_all(["td", "th"]):
            matching = [line for line in _cell_lines(cell) if _RULE_LINE.match(line)]
            if matching:
                lines = matching
                break

    return {"battles": battles, "stamina": stamina, "lines_jp": lines}


def _strip_html_comments(html):
    # Hidden <!-- ... --> blocks on guide pages are not shown to readers.
    import re
    return re.sub(r"<!--.*?-->", "", html, flags=re.S)


def parse(html: str) -> dict[str, Any]:
    html = _strip_html_comments(html)
    soup = parse_html(html)
    table = _floor_table(soup)
    floors: list[dict[str, Any]] = []
    current_floor: dict[str, Any] | None = None

    shared = None
    for row in table.find_all("tr")[1:]:
        cells = row.find_all(["th", "td"], recursive=False)
        floor_cell: Tag | None = None
        if len(cells) >= 3 and is_floor_label(cell_text(cells[0])):
            floor_cell = cells[0]
            enemy_cell, action_cell = cells[-2], cells[-1]
        elif len(cells) >= 2:
            enemy_cell, action_cell = cells[-2], cells[-1]
        elif (
            len(cells) == 1
            and shared is not None
            and shared[1] > 0
            and any(image_card_number(img) is not None for img in _images(cells[0]))
        ):
            # Rare spawns listed under a row whose action cell spans them (rowspan).
            enemy_cell, action_cell = cells[0], shared[0]
            shared = (shared[0], shared[1] - 1)
        else:
            continue
        if len(cells) >= 2:
            span = _row_span(action_cell)
            shared = (action_cell, span - 1) if span > 1 else None

        if floor_cell is not None:
            current_floor = make_floor(cell_text(floor_cell))
            floors.append(current_floor)
        if current_floor is None:
            raise ValueError("appmedia: encountered an enemy row before the first floor")

        enemy = _enemy(enemy_cell)
        actions, traits = actions_from_cell(action_cell, "appmedia")
        enemy["actions"] = actions
        enemy["traits_jp"] = traits
        current_floor["enemies"].append(enemy)

        if current_floor["number"] is None:
            current_floor["invade_floors"] = list(
                dict.fromkeys(current_floor["invade_floors"] + _parse_invade_notes(action_cell))
            )

    must, recommended = must_counter_lists(soup)
    return {
        "source": "appmedia",
        "dungeon_jp": parse_dungeon_name(soup),
        "rules": _basic_info(soup),
        "must_counter_jp": must,
        "recommended_jp": recommended,
        "floors": floors,
    }


def _parse_invade_notes(cell: Tag) -> list[int]:
    return invade_floors(cell_text(cell))

def _row_span(cell):
    try:
        return max(1, int(cell.get("rowspan", 1)))
    except (TypeError, ValueError):
        return 1

# --- gimmick orb icons (bomb, jammer, poison) become [爆弾]-style text ---
import re as _re_gimmick

_parse_gimmick_base = parse
_GIMMICK_IMG = _re_gimmick.compile(r'<img\b[^>]*?\balt="ギミック_(猛毒|毒|爆弾|お邪魔)ドロップ"[^>]*>')


def parse(html, *args, **kwargs):
    if isinstance(html, str):
        html = _GIMMICK_IMG.sub(lambda m: f"[{m.group(1)}]", html)
    return _parse_gimmick_base(html, *args, **kwargs)


# --- locked bomb icon (Bomb_Lock / ロック爆弾) becomes [ロック爆弾] ---
_parse_lockbomb_base = parse
_LOCK_BOMB_IMG = _re_gimmick.compile(r'<img\b[^>]*?\balt="(?:Bomb_Lock|ロック爆弾)"[^>]*>')


def parse(html, *args, **kwargs):
    if isinstance(html, str):
        html = _LOCK_BOMB_IMG.sub("[ロック爆弾]", html)
    return _parse_lockbomb_base(html, *args, **kwargs)
