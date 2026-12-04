"""Japanese PAD dungeon text annotation and English glossary."""

from __future__ import annotations

import copy
import re
import unicodedata
from decimal import Decimal
from typing import Any


CRITICAL_TAGS = {
    "Gravity",
    "Enemy shield",
    "Awoken bind",
    "Unmatchable",
    "Invade",
    "Void buffs",
    "Full-board change",
    "One-shot required",
    "Max HP halved",
    "Super blind",
    "Damage void",
    "Damage absorb",
    "Attribute absorb",
    "Combo void",
    "Skill bind",
    "Void assists",
    "Skill delay",
    "Bind",
    "Roulette",
    "Damage cap set",
    "Invulnerable",
    "Sliver-HP enrage",
    "Enrage",
    "Countdown lethal",
}

ORB_NAMES = {
    "火": "Fire",
    "水": "Water",
    "木": "Wood",
    "光": "Light",
    "闇": "Dark",
    "回復": "Heart",
    "お邪魔": "Jammer",
    "爆弾": "Bomb",
    "毒": "Poison",
    "猛毒": "Mortal poison",
}
TYPE_NAMES = {
    "神": "God",
    "ドラゴン": "Dragon",
    "悪魔": "Devil",
    "マシン": "Machine",
    "バランス": "Balanced",
    "攻撃": "Attacker",
    "体力": "Physical",
    "回復": "Healer",
    "進化用": "Evo material",
    "能力覚醒用": "Awoken material",
    "強化合成用": "Enhance material",
    "売却用": "Redeemable",
}
NUMBER_UNITS = {
    "万": Decimal(10_000),
    "億": Decimal(100_000_000),
    "兆": Decimal(1_000_000_000_000),
}

_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_AMOUNT = rf"{_NUMBER}(?:兆|億|万)?(?:{_NUMBER}(?:兆|億|万)?)*"
_NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)(兆|億|万)?")
_CIRCLED_ORDERS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_EXACT_ACTION_ANNOTATIONS = {
    "ダメージを与えられるようになる": "You can inflict damage",
    "全ドロップを入れ替える": "Refreshes board",
}
_HIT_RE = re.compile(
    rf"(?P<lower>{_AMOUNT})(?:\s*[〜～~−-]\s*(?P<upper>{_AMOUNT}))?\s*ダメージ"
)
_MULTI_HIT_RE = re.compile(r"の?連続攻撃")
_THORN_COUNT_RE = re.compile(
    r"ドロップ(?:を)?(\d+)個(?:を|が)?(?:トゲ|棘)|(?:トゲ|棘)(?:ドロップ)?(?:を)?(\d+)個"
)
_NORMAL_ORDER_RE = re.compile(r"通常(?:行動|攻撃)\s*(\d+)")
_COUNTDOWN_RE = re.compile(r"カウントダウン\s*(\d+)")


def normalize_text(text: str) -> str:
    """Apply the normalization used for Japanese guide text."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip()


def parse_japanese_number(value: str | int | float | Decimal) -> int | None:
    """Convert Japanese 万/億/兆 amounts or comma-separated digits to an integer."""
    if isinstance(value, (int, float, Decimal)):
        return int(value)

    text = normalize_text(value).replace(",", "").replace("約", "").replace(" ", "")
    matches = list(_NUMBER_RE.finditer(text))
    if not matches:
        return None

    total = sum(
        Decimal(match.group(1)) * NUMBER_UNITS.get(match.group(2), Decimal(1))
        for match in matches
    )
    return int(total)


def format_number(value: int) -> str:
    """Format a number with a three-significant-digit K/M/B/T suffix."""
    for divisor, suffix in (
        (1_000_000_000_000, "T"),
        (1_000_000_000, "B"),
        (1_000_000, "M"),
        (1_000, "K"),
    ):
        if value >= divisor:
            short = f"{value / divisor:.3g}"
            return f"{short}{suffix}"
    return str(value)


_TAG_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Awoken bind", re.compile(r"覚醒(?:スキル)?無効")),
    ("Unmatchable", re.compile(r"消せない(?:ドロップ)?|消去不可|消せなくなる")),
    ("Invade", re.compile(r"乱入")),
    ("Void buffs", re.compile(r"スキル効果(?:リセット|解除|打ち消し)|スキル効果を解除")),
    ("One-shot required", re.compile(r"ワンパン必須|1ターンで倒す")),
    ("Max HP halved", re.compile(r"最大HP半減|HP半減")),
    ("Super blind", re.compile(r"超暗闇")),
    ("Damage void", re.compile(r"ダメージ無効|\d+(?:\.\d+)?億以上無効")),
    ("Combo void", re.compile(r"コンボ以下無効")),
    ("Skill bind", re.compile(r"スキル封印|スキル使用不可")),
    ("Void assists", re.compile(r"アシスト無効")),
    ("Skill delay", re.compile(r"スキル遅延")),
    ("Bind", re.compile(r"バインド")),
    ("Invulnerable", re.compile(r"ダメージ(?:を|が)?与えられない|与えられなくなる")),
    ("Sliver-HP enrage", re.compile(r"ミリ残し発狂")),
    ("Damage absorb", re.compile(r"ダメージ吸収|\d+(?:\.\d+)?億以上吸収")),
    ("Attribute absorb", re.compile(r"属性吸収|ランダム1色吸収|(?:\[?(?:火|水|木|光|闇|回復)\]?)+吸収")),
    ("Combo absorb", re.compile(r"コンボ吸収|コンボ以下吸収")),
    ("Damage cap set", re.compile(r"上限値|ダメージ上限")),
    ("Status immunity", re.compile(r"状態異常無効")),
    ("Enemy shield", re.compile(r"シールド")),
    ("Board change", re.compile(r"盤面.{0,12}(?:変化|マス)|\d+[×x]\d+マス")),
    ("Move-time change", re.compile(r"操作時間")),
    ("Roulette", re.compile(r"ルーレット")),
    ("Blind", re.compile(r"(?<!超)暗闇")),
    ("Clouds", re.compile(r"雲")),
    ("Tape", re.compile(r"テープ|操作不可")),
    ("Locks", re.compile(r"ロック")),
    ("Poison", re.compile(r"毒")),
    ("Reduction required", re.compile(r"軽減必須")),
    ("Big hit / lethal", re.compile(r"大ダメージ|即死")),
    ("Enemy ATK up", re.compile(r"攻撃力(?:が)?\d+(?:\.\d+)?倍")),
    ("Reduce ATK", re.compile(r"攻撃力(?:が)?(?:激減|減少)")),
    ("Your RCV down", re.compile(r"回復力(?:が)?(?:半減|減少)")),
    ("Enemy DEF up", re.compile(r"防御力(?:が)?\d+(?:\.\d+)?(?:兆|億|万)増加")),
    ("Enemy damage reduction", re.compile(r"ダメージ(?:を)?(?:半減|激減)|受けるダメージを半減|\d+%軽減")),
    (
        "Orb change",
        re.compile(
            r"全ドロップ.{0,80}(?:変化|変換)|(?:両端|縦|最上段).{0,8}列.{0,80}(?:変化|変換)|(?:最上段|最下段)を.{0,40}?に(?:変化|変換)"
            r"|盤面を.{0,80}変化|回復陣|花火"
        ),
    ),
    ("Enemy attribute change", re.compile(r"自属性変更|敵の属性が.{1,16}に変化|属性変化")),
    ("No skyfall combos", re.compile(r"落ちコン(?:なし|無し|しなくなる)")),
    ("Combo reduction", re.compile(r"コンボ減算|コンボ減少")),
    ("Weakened orbs", re.compile(r"弱化|弱体化")),
    (
        "Thorn orbs",
        re.compile(r"トゲ目覚め|棘目覚め|トゲドロップ目覚め|" + _THORN_COUNT_RE.pattern),
    ),
    ("Jammers", re.compile(r"(?:お邪魔|\[お邪魔\])目覚め")),
    ("Bombs", re.compile(r"爆弾")),
    ("Skill charge", re.compile(r"スキルチャージ")),
    ("Skill haste", re.compile(r"スキルヘイスト")),
    ("Enemy turn timer change", re.compile(r"行動ターン(?:が)?.{0,12}変化")),
    ("Charging", re.compile(r"溜め")),
    ("Destroy orbs", re.compile(r"を破壊")),
    ("Gravity", re.compile(r"HP\d+[%％]の?割合ダメージ")),
)


def _is_enrage(text: str) -> bool:
    return bool(
        re.search(r"攻撃力(?:が)?\d+(?:\.\d+)?倍.{0,12}999ターン", text)
        or re.search(r"999ターン.{0,12}攻撃力(?:が)?\d+(?:\.\d+)?倍", text)
    )


def extract_tags(text_jp: str) -> list[str]:
    text = normalize_text(text_jp)
    tags = [name for name, pattern in _TAG_PATTERNS if pattern.search(text)]
    if "Destroy orbs" in tags and "Bombs" in tags:
        rest = re.sub(r"[\[\]火水木光闇回復お邪魔爆弾猛毒と・、]+(?:ドロップ)?を破壊", "", text)
        if "爆弾" not in rest:
            tags.remove("Bombs")

    if "超根性" in text:
        tags.append("Super resolve")
    elif "根性" in text:
        tags.append("Resolve")

    if _is_enrage(text):
        tags = [tag for tag in tags if tag != "Enemy ATK up"]
        tags.append("Enrage")
    else:
        attack = re.search(r"攻撃力(?:が)?(\d+(?:\.\d+)?)倍", text)
        if attack:
            if Decimal(attack.group(1)) < 1:
                tags = [tag for tag in tags if tag != "Enemy ATK up"]
                tags.append("Reduce ATK")
            elif "Enemy ATK up" not in tags:
                tags.append("Enemy ATK up")

    if re.search(
        r"(?:火|水|木|光|闇|回復|お邪魔|爆弾|猛毒|毒)ドロップ目覚め"
        r"|(?:火|水|木|光|闇|回復|猛毒|毒)目覚め",
        text,
    ):
        tags.append("Skyfall increase")
    if re.search(r"(?:\[(?:火|水|木|光|闇|回復|猛毒|毒)\])+(?:ドロップ)?目覚め", text):
        tags.append("Skyfall increase")
    if re.search(
        r"(?:\[(?:火|水|木|光|闇|回復|お邪魔|ロック爆弾|爆弾|猛毒|毒)\]|"
        r"(?:火|水|木|光|闇|回復|お邪魔|爆弾|猛毒|毒)(?:ドロップ)?)を?\d+個(?:ずつ)?生成",
        text,
    ):
        tags.append("Orbs spawned")
        tags = [tag for tag in tags if tag != "Poison"]
    if "Skyfall increase" in tags or "Roulette" in tags:
        tags = [tag for tag in tags if tag != "Poison"]
    if "先制" in text:
        tags.append("Preemptive")
    if _is_full_board_change(text):
        tags.append("Full-board change")

    return list(dict.fromkeys(tags))


def is_critical(tag: str) -> bool:
    return tag in CRITICAL_TAGS


def parse_timing(timing_jp: str, order: int | str | None = None) -> dict[str, str]:
    text = normalize_text(timing_jp)
    if text and re.search(r"順番に.*使用", text):
        label = "Repeats in order" if "繰り返し" in text else "Used in order"
        return {"kind": "sequence", "label": label}
    if not text or "先制" in text:
        return {"kind": "preemptive", "label": "Preemptive"}

    countdown = _COUNTDOWN_RE.search(text)
    if countdown:
        # annotate_record turns these into turns once it has seen the whole enemy.
        return {"kind": "countdown", "label": f"Countdown {countdown.group(1)}"}

    if "全部位破壊時" in text:
        return {"kind": "all_parts_break", "label": "When all parts break"}
    if "部位破壊時" in text:
        return {"kind": "part_break", "label": "When a part breaks"}
    if "超根性発動時" in text or text == "超根性":
        return {"kind": "on_super_resolve", "label": "On super resolve"}
    if "死亡時" in text:
        return {"kind": "on_death", "label": "On death"}
    if "パズル教室クリア後" in text:
        return {"kind": "after_lesson", "label": "After the puzzle test"}
    if "成功時" in text:
        return {"kind": "lesson_pass", "label": "Puzzle test passed"}
    if "失敗時" in text:
        return {"kind": "lesson_fail", "label": "Puzzle test failed"}
    if "ランダムに使用" in text:
        return {"kind": "random", "label": "One at random"}

    match = re.search(r"(\d+)\s*コンボ以上時", text)
    if match:
        return {"kind": "combo_ge", "label": f"If {match.group(1)}+ combos"}
    match = re.search(r"(\d+)\s*コンボ以下時", text)
    if match:
        return {"kind": "combo_le", "label": f"If {match.group(1)} or fewer combos"}
    match = re.search(r"残り(\d+)体以下になると", text)
    if match:
        return {"kind": "remaining_le", "label": f"When {match.group(1)} or fewer remain"}
    match = re.search(r"残り(\d+)体(?:になると|時)", text)
    if match:
        return {"kind": "remaining_eq", "label": f"When {match.group(1)} remains"}
    match = re.search(r"HP\s*(\d+)%以下(?:時)?", text)
    if match:
        return {"kind": "hp_below", "label": f"Below {match.group(1)}% HP"}
    match = re.search(r"(\d+)回目行動時", text)
    if match:
        return {"kind": "nth_action", "label": f"Action {match.group(1)}"}
    if "初回行動" in text:
        return {"kind": "first_action", "label": "First action"}
    match = re.search(r"(\d+)ターン毎", text)
    if match:
        return {"kind": "every_n_turns", "label": f"Every {match.group(1)} turns"}
    if "毎ターン" in text:
        return {"kind": "every_turn", "label": "Every turn"}
    match = re.search(r"(\d+)ターン目", text)
    if match:
        return {"kind": "turn", "label": f"Turn {match.group(1)}"}
    if "通常行動" in text or "通常攻撃" in text:
        ordinal = _timing_order(timing_jp)
        if ordinal is None:
            ordinal = _parse_order(order)
        return {
            "kind": "normal",
            "label": f"Normal action {ordinal}" if ordinal is not None else "Normal action",
        }
    return {"kind": "unknown", "label": "Unknown timing"}


def _parse_order(order: int | str | None) -> int | None:
    if order is None:
        return None
    if isinstance(order, int):
        return order
    match = re.search(r"\d+", normalize_text(order))
    return int(match.group()) if match else None


def _timing_order(timing_jp: str) -> int | None:
    """Read the action number written in a timing header, e.g. 通常行動①."""
    for character in timing_jp:
        if character in _CIRCLED_ORDERS:
            return _CIRCLED_ORDERS.index(character) + 1
    match = _NORMAL_ORDER_RE.search(normalize_text(timing_jp))
    return int(match.group(1)) if match else None


def extract_details(text_jp: str, order: int | str | None = None) -> list[str]:
    order_number = _parse_order(order)
    marker = re.match(r"\s*([①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳])", text_jp)
    if marker and (
        order_number is None
        or _CIRCLED_ORDERS.index(marker.group(1)) + 1 == order_number
    ):
        text_jp = text_jp[marker.end() :]
    text = normalize_text(text_jp)
    details: list[str] = []

    for match in re.finditer(r"(\d+)ターン(?!目|毎)(?:の間)?", text):
        if match.group(1) != "999":
            unit = "turn" if match.group(1) == "1" else "turns"
            details.append(f"for {match.group(1)} {unit}")

    threshold = re.search(
        r"(\d+(?:\.\d+)?(?:億|万))以上(?=(?:ダメージ)?(?:無効|吸収))",
        text,
    )
    if threshold:
        amount = parse_japanese_number(threshold.group(1))
        if amount is not None:
            details.append(f"{format_number(amount)} or more")

    match = re.search(r"(\d+)\s*コンボ以下", text)
    if match:
        details.append(f"{match.group(1)} or fewer combos")

    defense = re.search(r"防御力(?:が)?\s*(\d+(?:\.\d+)?億)増加", text)
    if defense:
        amount = parse_japanese_number(defense.group(1))
        if amount is not None:
            details.append(f"DEF +{format_number(amount)}")

    if "操作時間" in text:
        seconds = re.search(r"操作時間[^0-9]{0,8}(\d+(?:\.\d+)?)秒", text)
        multiplier = re.search(r"操作時間[^0-9]{0,8}(\d+(?:\.\d+)?)倍", text)
        reduction = re.search(r"操作時間[^0-9]{0,8}(\d+(?:\.\d+)?)%", text)
        if seconds:
            n = seconds.group(1)
            suffix = text[seconds.end() : seconds.end() + 8]
            if re.match(r"(?:減少|短縮)", suffix):
                details.append(f"reduced by {n} seconds")
            else:
                details.append(f"set to {n} seconds")
        elif multiplier:
            details.append(f"×{multiplier.group(1)}")
        elif reduction:
            details.append(f"reduced by {reduction.group(1)}%")
        elif "半減" in text:
            details.append("reduced by 50%")
        elif "激減" in text:
            details.append("greatly reduced (percentage unspecified)")
        elif re.search(r"操作時間.{0,12}(?:減少|短縮)", text):
            details.append("reduced (amount unspecified)")
    else:
        percent = re.search(r"(\d+)%軽減", text)
        if percent:
            details.append(f"{percent.group(1)}%")
        elif "半減" in text:
            details.append("50%")

    attack_multiplier = re.search(r"攻撃力(?:が)?(\d+(?:\.\d+)?)倍", text)
    attack_down_multiplier = re.search(
        r"攻撃力.{0,20}?(?:激減|減少|低下).{0,8}?\(?(\d+(?:\.\d+)?)倍",
        text,
    )
    attack_down_percent = re.search(
        r"攻撃力.{0,20}?(?:激減|減少|低下).{0,8}?\(?(\d+(?:\.\d+)?)%",
        text,
    )
    reduced_multiplier = next(
        (
            Decimal(found.group(1))
            for found in (attack_multiplier, attack_down_multiplier)
            if found and Decimal(found.group(1)) < 1
        ),
        None,
    )
    if reduced_multiplier is not None:
        amount = (Decimal(1) - reduced_multiplier) * 100
        details.append(f"ATK reduced by {format(amount.normalize(), 'f')}%")
    elif attack_down_percent:
        details.append(f"ATK reduced by {attack_down_percent.group(1)}%")
    elif "攻撃力" in text and re.search(r"激減|減少|低下", text):
        details.append("ATK greatly reduced (percentage unspecified)")
    elif attack_multiplier:
        details.append(f"×{attack_multiplier.group(1)}")

    colors = _orb_names_in(text)
    if colors:
        details.append(", ".join(colors))
    elif "ルーレット" in text:
        details.append("All colors")

    board = re.search(r"(\d+)\s*[×x]\s*(\d+)", text)
    if board:
        details.append(f"{board.group(1)}×{board.group(2)}")

    count = re.search(r"(\d+)個(ずつ)?生成", text)
    if count and "ルーレット" not in text:
        unit = "orbs each" if count.group(2) else "orbs"
        details.append(f"{count.group(1)} {unit}")
    thorns = _THORN_COUNT_RE.search(text)
    if thorns:
        details.append(f"{thorns.group(1) or thorns.group(2)} orbs")
    if "ルーレット" in text:
        positions = re.search(r"ルーレット(?:を)?\s*(\d+)\s*個", text)
        if not positions:
            positions = re.search(r"(\d+)\s*マス(?=.{0,20}ルーレット)", text)
        if positions:
            details.append(f"{positions.group(1)} orbs")
        if "最下段" in text:
            details.append("Bottom row")

    cap = re.search(
        rf"(?:上限値|ダメージ上限)(?:が|は|[:：]|\s)*({_NUMBER}(?:兆|億|万)?)",
        text,
    )
    if cap:
        amount = parse_japanese_number(cap.group(1))
        if amount is not None:
            details.append(f"cap {format_number(amount)}")

    if "スキルヘイスト" in text:
        haste = re.search(r"スキルヘイスト[^0-9]{0,16}(\d+)ターン", text)
        if haste:
            count = haste.group(1)
            duration = f"for {count} turns"
            details = [detail for detail in details if detail != duration]
            details.append(f"+{count} turn" if count == "1" else f"+{count} turns")

    shield = re.search(
        r"シールド(?:\s*[（(][^）)]*[）)])?(?:を)?\s*(\d+)\s*(?:枚|個|つ)",
        text,
    )
    if shield:
        count = int(shield.group(1))
        details.append(f"{count} shield" if count == 1 else f"{count} shields")

    if "根性" in text:
        threshold = re.search(r"(?:超根性|根性)\s*[:：]?\s*(\d+)%", text)
        details.append(f"{threshold.group(1) if threshold else '50'}%")

    # random-colour absorb
    random_absorb = re.search(r"ランダム(\d+)(?:属性|色)吸収", normalize_text(text_jp))
    if random_absorb:
        n = random_absorb.group(1)
        details.append(f"{n} random color" if n == "1" else f"{n} random colors")
    return list(dict.fromkeys(details))


def _add_orb_names(fragment: str, names: list[str]) -> None:
    """Add the orbs named in a fragment. 猛毒 never also counts as 毒."""
    has_mortal_poison = "猛毒" in fragment
    rest = fragment.replace("猛毒", "")
    for orb, name in ORB_NAMES.items():
        present = has_mortal_poison if orb == "猛毒" else orb in rest
        if present and name not in names:
            names.append(name)


def _orb_names_in(text: str) -> list[str]:
    names: list[str] = []
    for match in re.finditer(r"\[([火水木光闇回復お邪魔爆弾猛毒]+)\]", text):
        _add_orb_names(match.group(1), names)

    board_target = re.search(
        r"(?:盤面を|全ドロップ(?:を)?)(?P<target>.*?)(?:変化|変換|にする|に変える)",
        text,
    )
    target_text = board_target.group("target") if board_target else ""
    for match in re.finditer(r"([火水木光闇回復お邪魔爆弾]+)(?:陣|花火)", text):
        target_text += match.group(1)
    for match in re.finditer(r"([火水木光闇回復お邪魔爆弾]+)ルーレット", text):
        target_text += match.group(1)
    for match in re.finditer(r"([火水木光闇回復お邪魔爆弾猛毒と・、]+)(?:ドロップ)?を破壊", text):
        target_text += match.group(1)
    if target_text:
        _add_orb_names(target_text, names)
    return names


def _is_full_board_change(text: str) -> bool:
    has_full_board_phrase = bool(
        "全ドロップ" in text
        or re.search(r"盤面を.{0,40}(?:変化|変換|にする|に変える)", text)
        or re.search(r"[火水木光闇回復お邪魔爆弾]+(?:陣|花火)", text)
    )
    colors = _orb_names_in(text)
    return has_full_board_phrase and 1 <= len(colors) <= 2


def extract_hit(text_jp: str) -> tuple[int | None, list[str]]:
    text_jp = re.sub(rf"^\s*[{_CIRCLED_ORDERS}]\s*", "", text_jp)
    text = normalize_text(text_jp)
    match = _HIT_RE.search(text)
    if not match:
        return None, []

    amount = parse_japanese_number(match.group("upper") or match.group("lower"))
    if amount is None:
        return None, []

    details: list[str] = []
    multiplier_detail = re.match(r"\s*[×x]\s*(\d+)", text[match.end() :])
    if multiplier_detail:
        amount *= int(multiplier_detail.group(1))

    # (○倍時): the hit already includes the multiplier; flagged as already_enraged
    return amount, details


def _compose_text(tags: list[str], details: list[str]) -> str:
    labels = list(tags)
    remaining = list(details)
    if "Thorn orbs" in labels:
        count = next((d for d in remaining if re.fullmatch(r"\d+ orbs", d or "")), None)
        if count:
            remaining.remove(count)
            labels[labels.index("Thorn orbs")] = f"Create {count.split()[0]} thorn orbs"
    if "Destroy orbs" in labels:
        orb_words = {name.lower() for name in ORB_NAMES.values()}
        colors = next(
            (d for d in remaining if d and all(part.lower() in orb_words for part in d.split(", "))),
            None,
        )
        if colors:
            remaining.remove(colors)
            names = [part.lower() for part in colors.split(", ")]
            if len(names) > 2:
                joined = f"{', '.join(names[:-1])}, and {names[-1]}"
            else:
                joined = " and ".join(names)
            labels[labels.index("Destroy orbs")] = f"Destroy {joined} orbs"
    if "Damage cap set" in labels:
        cap = next((detail for detail in remaining if detail.startswith("cap ")), None)
        if cap:
            labels[labels.index("Damage cap set")] = f"Damage cap set to {cap[4:]}"
            remaining.remove(cap)
    if "Skill haste" in labels:
        haste = next(
            (detail for detail in remaining if re.fullmatch(r"\+\d+ turns?", detail)),
            None,
        )
        if haste:
            labels[labels.index("Skill haste")] = f"Skill haste {haste}"
            remaining.remove(haste)
    if "Enemy shield" in labels:
        shield = next(
            (detail for detail in remaining if re.fullmatch(r"\d+ shields?", detail)),
            None,
        )
        if shield:
            labels[labels.index("Enemy shield")] = f"Generate {shield}"
            remaining.remove(shield)
    line = ", ".join(labels)
    if remaining:
        sep = " - "
        line += f" ({sep.join(remaining)})"
    return line


def _is_pure_damage(text_jp: str) -> bool:
    text = normalize_text(text_jp)
    text = re.sub(rf"^[{_CIRCLED_ORDERS}]\s*", "", text)
    match = _HIT_RE.search(text)
    if not match:
        return False
    text = text[: match.start()] + text[match.end() :]
    text = re.sub(r"[（(]\s*\d+(?:\.\d+)?倍時\s*[）)]", "", text)
    text = _MULTI_HIT_RE.sub("", text)
    text = re.sub(r"[\s、,。・:：+!！?？()（）]", "", text)
    return not text


def annotate_action(action: dict[str, Any]) -> dict[str, Any]:
    annotated = copy.deepcopy(action)
    text_jp = str(annotated.get("text_jp", ""))
    tags = extract_tags(text_jp)
    timing = parse_timing(str(annotated.get("timing_jp", "")), annotated.get("order"))
    hit, hit_details = extract_hit(text_jp)
    details = list(
        dict.fromkeys(
            [*extract_details(text_jp, annotated.get("order")), *hit_details]
        )
    )
    if timing["kind"] == "preemptive" and "Preemptive" not in tags:
        tags.append("Preemptive")

    annotated.update(
        {
            "tags": tags,
            "timing_kind": timing["kind"],
            "when": timing["label"],
            "hit": hit,
            "details": details,
            "enraged": any(detail.startswith("at ×") for detail in details),
            "text": _compose_text(tags, details),
        }
    )
    if hit is not None and not (set(tags) - {"Preemptive"}) and _is_pure_damage(text_jp):
        annotated["text"] = (
            "Multi-hit attack"
            if _MULTI_HIT_RE.search(normalize_text(text_jp))
            else "Normal attack"
        )
    exact_annotation = _EXACT_ACTION_ANNOTATIONS.get(normalize_text(text_jp))
    if exact_annotation:
        annotated["text"] = exact_annotation
    return annotated


def annotate_record(record: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a source record with action annotations added."""
    annotated = copy.deepcopy(record)
    for floor in annotated.get("floors", []):
        for enemy in floor.get("enemies", []):
            enemy["traits"] = [
                english_trait(trait) for trait in enemy.get("traits_jp", [])
            ]
            enemy["traits"] = [trait for trait in enemy["traits"] if trait is not None]
            for action in enemy.get("actions", []):
                action.update(annotate_action(action))
            _number_countdown_turns(enemy.get("actions", []))
            _mark_enraged_hits(enemy.get("actions", []))
    return annotated


def _number_countdown_turns(actions: list[dict[str, Any]]) -> None:
    """Turn countdown headers into turns: the highest count is Turn 1."""
    counts: dict[int, int] = {}
    for index, action in enumerate(actions):
        if action.get("timing_kind") != "countdown":
            continue
        match = _COUNTDOWN_RE.search(normalize_text(str(action.get("timing_jp", ""))))
        if match:
            counts[index] = int(match.group(1))
    if not counts:
        return
    highest = max(counts.values())
    for index, count in counts.items():
        actions[index]["timing_kind"] = "turn"
        actions[index]["when"] = f"Turn {highest - count + 1}"


def _mark_enraged_hits(actions: list[dict[str, Any]]) -> None:
    has_one_turn_preemptive_attack_up = any(
        action.get("timing_kind") == "preemptive"
        and "Enemy ATK up" in action.get("tags", [])
        and "for 1 turn" in action.get("details", [])
        for action in actions
    )
    for action in actions:
        if action.get("hit") is None:
            continue
        action["enraged"] = bool(
            action.get("enraged")
            or (
                has_one_turn_preemptive_attack_up
                and action.get("timing_kind") == "first_action"
            )
        )


def english_trait(trait_jp: str) -> str | None:
    text = normalize_text(trait_jp)
    if "超根性" in text:
        match = re.search(
            r"(?:HP\s*|超根性\s*[:：]\s*)(\d+|？|\?)(%|兆|億|万)?",
            text,
        )
        if not match:
            return "Super resolve at 50%"
        value = match.group(1).replace("？", "?")
        if value == "?":
            value = "50"
        unit = match.group(2)
        if unit == "%":
            return f"Super resolve at {value}%"
        if unit in NUMBER_UNITS:
            amount = parse_japanese_number(f"{value}{unit}")
            if amount is not None:
                return f"Super resolve at {format_number(amount)} HP"
        return "Super resolve at ?%"
    if "根性" in text:
        match = re.search(r"(?:超根性|根性)\s*[:：]?\s*(\d+)%", text)
        return f"Resolve at {match.group(1) if match else '50'}%"
    if "半減" in text:
        types = [
            TYPE_NAMES[name]
            for name in re.findall(r"([^\s\[\]【】]+?)タイプ", text)
            if name in TYPE_NAMES
        ]
        if not types:
            return "Takes half damage from certain types"
        if len(types) == 1:
            return f"Takes half damage from {types[0]} types"
        return f"Takes half damage from {', '.join(types[:-1])} and {types[-1]} types"
    match = re.search(r"(\d+)ターン行動", text)
    if match:
        return f"Acts every {match.group(1)} turns"
    return None

# already enraged flag
_annotate_action_base = annotate_action


def annotate_action(action, *args, **kwargs):
    result = _annotate_action_base(action, *args, **kwargs)
    target = result if isinstance(result, dict) else action
    text = unicodedata.normalize("NFKC", action.get("text_jp") or "")
    if target.get("hit") and re.search(r"\(\s*\d+(?:\.\d+)?倍時\s*\)", text):
        target["already_enraged"] = True
    return result


# gravity: 現HP350%割合ダメージ -> "350% of current HP"
_GRAVITY_RE = re.compile(r"(現)?HP(\d+)[%％]の?割合ダメージ")
_extract_details_base = extract_details


def extract_details(text, *args, **kwargs):
    details = _extract_details_base(text, *args, **kwargs)
    found = [f"{m.group(2)}% of {'current ' if m.group(1) else ''}HP" for m in _GRAVITY_RE.finditer(text or "")]
    if not found:
        return details
    as_tuple = isinstance(details, tuple)
    details = list(details or [])
    for d in found:
        if d not in details:
            details.append(d)
    return tuple(details) if as_tuple else details


# --- move time and RCV labels ---
CRITICAL_TAGS.add("RCV void")

_RCV_VOID_RE = re.compile(r"回復力(?:が|を)?(?:0(?:\.0+)?倍|0%|0に|無効)")
_RCV_MULTIPLIER_RE = re.compile(r"回復力(?:が|を)?(\d+(?:\.\d+)?)倍")
_RCV_HALVED_RE = re.compile(r"回復力(?:が|を)?半減")

_extract_tags_rcv_base = extract_tags


def extract_tags(text_jp: str) -> list[str]:
    tags = _extract_tags_rcv_base(text_jp)
    text = normalize_text(text_jp)
    if _RCV_VOID_RE.search(text):
        tags = [tag for tag in tags if tag != "Your RCV down"]
        tags.append("RCV void")
    else:
        rcv = _RCV_MULTIPLIER_RE.search(text)
        if rcv and Decimal(rcv.group(1)) < 1 and "Your RCV down" not in tags:
            tags.append("Your RCV down")
    return list(dict.fromkeys(tags))


_extract_details_rcv_base = extract_details


def extract_details(text, *args, **kwargs):
    details = _extract_details_rcv_base(text, *args, **kwargs)
    normalized = normalize_text(text or "")
    if "回復力" not in normalized or _RCV_VOID_RE.search(normalized):
        return details
    as_tuple = isinstance(details, tuple)
    details = list(details or [])
    rcv = _RCV_MULTIPLIER_RE.search(normalized)
    if rcv and Decimal(rcv.group(1)) < 1:
        details.append(f"RCV ×{rcv.group(1)}")
    elif _RCV_HALVED_RE.search(normalized):
        if "50%" in details and "半減" not in _RCV_HALVED_RE.sub("", normalized):
            details.remove("50%")
        details.append("RCV halved")
    details = list(dict.fromkeys(details))
    return tuple(details) if as_tuple else details


_MOVE_TIME_LABELS = (
    (r"×(\d+(?:\.\d+)?)", "Move time ×{0}"),
    (r"reduced by 50%", "Move time halved"),
    (r"reduced by (\d+(?:\.\d+)?)%", "Move time −{0}%"),
    (r"reduced by (\d+(?:\.\d+)?) seconds", "Move time −{0}s"),
    (r"set to (\d+(?:\.\d+)?) seconds", "Move time set to {0}s"),
    (r"greatly reduced \(percentage unspecified\)", "Move time greatly reduced"),
    (r"reduced \(amount unspecified\)", "Move time reduced"),
)


def _move_time_label(detail: str) -> str | None:
    for pattern, label in _MOVE_TIME_LABELS:
        match = re.fullmatch(pattern, detail)
        if match:
            return label.format(*match.groups())
    return None


def _relabel(labels, remaining, tag, label_for) -> None:
    if tag not in labels:
        return
    for detail in remaining:
        label = label_for(detail)
        if label:
            labels[labels.index(tag)] = label
            remaining.remove(detail)
            return


_compose_text_rcv_base = _compose_text


def _compose_text(tags: list[str], details: list[str]) -> str:
    labels, remaining = list(tags), list(details)
    _relabel(labels, remaining, "Move-time change", _move_time_label)
    _relabel(labels, remaining, "Your RCV down", lambda d: d if d.startswith("RCV ") else None)
    return _compose_text_rcv_base(labels, remaining)


# --- GameWith wording: orb shuffle, enemy attribute change ---
_TAG_PATTERN_EXTRAS = {
    "Enemy attribute change": r"(?<!ドロップの)(?<!ドロップ)属性が変化",
}


def _with_extras(patterns):
    out, missing = [], set(_TAG_PATTERN_EXTRAS)
    for name, rx in patterns:
        extra = _TAG_PATTERN_EXTRAS.get(name)
        if extra:
            missing.discard(name)
            rx = re.compile(f"(?:{rx.pattern})|(?:{extra})", rx.flags)
        out.append((name, rx))
    if missing:
        raise KeyError(f"no tag pattern for: {sorted(missing)}")
    return type(patterns)(out) if isinstance(patterns, tuple) else out


_TAG_PATTERNS = _with_extras(_TAG_PATTERNS)


# --- Board refresh split out of Orb change ---
_TAG_PATTERNS = type(_TAG_PATTERNS)(
    list(_TAG_PATTERNS) + [("Board refresh", re.compile(r"ドロップリフレッシュ|ドロップを入れ替え"))]
)


# --- Full-board change replaces Board change / Orb change ---
_extract_tags_fullboard_base = extract_tags

_FULL_BOARD_COVERS = {"Board change", "Orb change"}


def extract_tags(text_jp: str) -> list[str]:
    tags = _extract_tags_fullboard_base(text_jp)
    if "Full-board change" in tags:
        tags = [tag for tag in tags if tag not in _FULL_BOARD_COVERS]
    return tags


# --- Full-board: orb-type tags folded in, 暗闇 is not Dark ---
_orb_names_in_blind_base = _orb_names_in


def _orb_names_in(text: str) -> list[str]:
    """暗闇 (blind) contains 闇 but never names Dark orbs."""
    return _orb_names_in_blind_base(text.replace("超暗闇", "◇").replace("暗闇", "◇"))


_ORB_TAG_COVERS = {
    "Poison": {"Poison", "Mortal poison"},
    "Bombs": {"Bomb"},
    "Jammers": {"Jammer"},
}

_extract_tags_orbtype_base = extract_tags


def extract_tags(text_jp: str) -> list[str]:
    tags = _extract_tags_orbtype_base(text_jp)
    if "Full-board change" in tags:
        colors = set(_orb_names_in(text_jp))
        tags = [tag for tag in tags if not (_ORB_TAG_COVERS.get(tag, set()) & colors)]
    return tags


_WHOLE_BOARD_BLIND = re.compile(r"(?:全ドロップ|盤面)を?(?:超)?暗闇")

_extract_details_blind_base = extract_details


def extract_details(text, *args, **kwargs):
    details = _extract_details_blind_base(text, *args, **kwargs)
    if _WHOLE_BOARD_BLIND.search(text or "") and "Whole board" not in details:
        details = list(details) + ["Whole board"]
    return details


# --- Destroy all-except, 破壊 without を, tape location ---
_MAIN_SIX = ["Fire", "Water", "Wood", "Light", "Dark", "Heart"]
_DESTROY_ANY = re.compile(r"(?:\]|[火水木光闇回復お邪魔爆弾猛毒])(?:ドロップ)?を?破壊")
_EXCEPT_DESTROY = re.compile(r"((?:\[[^\]]+\])+|[火水木光闇回復]+)(?:ドロップ)?以外(?:のドロップ)?を?破壊")
_TAPE_PLACES = [
    ("最下段", "Bottom row"),
    ("最上段", "Top row"),
    ("左端", "Left column"),
    ("右端", "Right column"),
    ("両端", "Both edge columns"),
]
_PLACE_WORDS = {en for _, en in _TAPE_PLACES}

_extract_tags_destroy_base = extract_tags


def extract_tags(text_jp: str) -> list[str]:
    tags = _extract_tags_destroy_base(text_jp)
    if "Destroy orbs" not in tags and _DESTROY_ANY.search(text_jp or ""):
        tags = list(tags) + ["Destroy orbs"]
    return tags


def _color_detail_index(details):
    names = set(ORB_NAMES.values())
    for i, d in enumerate(details):
        parts = (d or "").split(", ")
        if parts and all(part in names for part in parts):
            return i
    return None


def _join_names(names):
    return " and ".join(names) if len(names) <= 2 else f"{', '.join(names[:-1])}, and {names[-1]}"


_extract_details_destroy_base = extract_details


def extract_details(text, *args, **kwargs):
    details = list(_extract_details_destroy_base(text, *args, **kwargs))
    t = text or ""
    m = _EXCEPT_DESTROY.search(t)
    if m:
        kept: list[str] = []
        _add_orb_names(m.group(1).replace("[", "").replace("]", ""), kept)
        if kept:
            joined = ", ".join(kept)
            if joined in details:
                details.remove(joined)
            details.append("all except " + _join_names(kept))
    elif _DESTROY_ANY.search(t):
        i = _color_detail_index(details)
        if i is not None:
            parts = details[i].split(", ")
            if len(parts) == 5 and set(parts) <= set(_MAIN_SIX):
                missing = [c for c in _MAIN_SIX if c not in parts]
                details[i] = "all except " + missing[0]
    if re.search(r"操作不可|テープ", t):
        for jp, en in _TAPE_PLACES:
            if jp in t:
                if en not in details:
                    details.append(en)
                break
    return details


_compose_text_destroy_base = _compose_text


def _compose_text(tags, details):
    labels = list(tags)
    remaining = list(details)
    if "Destroy orbs" in labels:
        ex = next((d for d in remaining if d.startswith("all except ")), None)
        if ex:
            remaining.remove(ex)
            labels[labels.index("Destroy orbs")] = "Destroy all orbs except " + ex[len("all except "):]
    if "Tape" in labels:
        place = next((d for d in remaining if d in _PLACE_WORDS), None)
        if place:
            remaining.remove(place)
            labels[labels.index("Tape")] = "Tape on " + place[0].lower() + place[1:]
    return _compose_text_destroy_base(labels, remaining)


# --- '+以下①~③いずれか使用' after a hit is still plain damage ---
_ONE_OF_BELOW = re.compile(r"[+＋]?\s*以下\s*[①-⑨1-9]\s*[~～〜\-]\s*[①-⑨1-9]\s*の?いずれか(?:を)?使用")
_is_pure_damage_one_of_base = _is_pure_damage


def _is_pure_damage(text, *args, **kwargs):
    return _is_pure_damage_one_of_base(_ONE_OF_BELOW.sub("", text or ""), *args, **kwargs)


# --- row/column orb change: pair each row with its colour ---
_ROW_PLACE = "最上段|最下段|左端|右端|両端"
_ROW_COLS = r"(?:\[[^\]]+\])+|(?:回復|[火水木光闇])+"
_ROW_GROUP = re.compile(
    rf"(?:(?:{_ROW_PLACE})の?(?:横1列|縦1列|1列|列)?を(?:{_ROW_COLS})\s*[/／・、]?\s*)+に(?:変化|変換)"
)
_ROW_ONE = re.compile(rf"({_ROW_PLACE})の?(?:横1列|縦1列|1列|列)?を({_ROW_COLS})")
_ROW_EN = dict(_TAPE_PLACES)
_ROW_ORB_FALLBACK = {"火": "Fire", "水": "Water", "木": "Wood", "光": "Light", "闇": "Dark", "回復": "Heart"}


def _row_orb_en(jp):
    return ORB_NAMES.get(jp) or ORB_NAMES.get(f"[{jp}]") or _ROW_ORB_FALLBACK.get(jp) or jp


def _row_color_pairs(text):
    pairs, colors = [], []
    for group in _ROW_GROUP.finditer(text or ""):
        for m in _ROW_ONE.finditer(group.group(0)):
            raw = m.group(2)
            jp = re.findall(r"\[([^\]]+)\]", raw) if raw.startswith("[") else re.findall(r"回復|[火水木光闇]", raw)
            names = [_row_orb_en(c) for c in jp]
            colors += names
            pairs.append(f"{_ROW_EN[m.group(1)]} → {' & '.join(names)}")
    return pairs, colors


_extract_details_rowcolor_base = extract_details


def extract_details(text, *args, **kwargs):
    details = _extract_details_rowcolor_base(text, *args, **kwargs)
    pairs, colors = _row_color_pairs(text)
    if not pairs:
        return details
    as_tuple = isinstance(details, tuple)
    details = list(details or [])
    wanted = set(colors)
    keep, at = [], None
    for d in details:
        parts = [x.strip() for x in (d or "").split(",")]
        if parts and all(x in wanted for x in parts):
            if at is None:
                at = len(keep)
            continue
        keep.append(d)
    joined = ", ".join(pairs)
    if joined not in keep:
        keep.insert(len(keep) if at is None else at, joined)
    return tuple(keep) if as_tuple else keep


# --- full-board change counts at any number of colours ---
def _is_full_board_change(text: str) -> bool:
    # 盤面を[火][光][回復]に変化 is as much a full-board change as one or two colours
    has_full_board_phrase = bool(
        "全ドロップ" in text
        or re.search(r"盤面を.{0,40}(?:変化|変換|にする|に変える)", text)
        or re.search(r"[火水木光闇回復お邪魔爆弾]+(?:陣|花火)", text)
    )
    return has_full_board_phrase and len(_orb_names_in(text)) >= 1


# --- plain-English action lines ---
_compose_text_plain_base = _compose_text
_PLAIN_COLORS = r"(?:\d+ random colors?|[A-Za-z][A-Za-z ,]*)"


def _plain_take(remaining, pattern):
    for d in list(remaining):
        m = re.fullmatch(pattern, d or "")
        if m:
            remaining.remove(d)
            return m
    return None


def _compose_text(tags, details):
    # turn count last as "(N turns)", details folded into the phrase, Preemptive left to the timing label
    labels = [t for t in tags if t != "Preemptive"]
    if not labels:
        if "Preemptive" not in tags:
            return _compose_text_plain_base(tags, details)
        labels = ["Preemptive"]
    remaining = list(details)
    turns = _plain_take(remaining, r"for (\d+) turns?")

    def swap(tag, new):
        if tag in labels:
            labels[labels.index(tag)] = new

    if "Clouds" in labels:
        size = _plain_take(remaining, r"\d+×\d+")
        if size:
            swap("Clouds", size.group(0) + " clouds")
            if "Board change" in labels:
                labels.remove("Board change")
    if "Board change" in labels:
        size = _plain_take(remaining, r"\d+×\d+")
        if size:
            swap("Board change", size.group(0) + " board size change")
    swap("Status immunity", "Status shield")
    if "Weakened orbs" in labels:
        count = _plain_take(remaining, r"(\d+) orbs?")
        if count:
            swap("Weakened orbs", f"Weaken {count.group(1)} orbs")
        elif turns:
            swap("Weakened orbs", "Weakened orbs skyfall")
    for tag, verb in (("Combo absorb", "Absorbs"), ("Combo void", "Voids")):
        if tag in labels:
            m = _plain_take(remaining, r"(\d+) or fewer combos")
            if m:
                swap(tag, f"{verb} damage from {m.group(1)} or fewer combos")
    for tag, verb in (("Damage absorb", "Absorbs"), ("Damage void", "Voids")):
        if tag in labels:
            m = _plain_take(remaining, r"(\S+) or more")
            if m:
                swap(tag, f"{verb} damage of {m.group(1)} or more")
    if "Attribute absorb" in labels:
        m = _plain_take(remaining, _PLAIN_COLORS)
        if m:
            swap("Attribute absorb", "Absorbs damage from " + m.group(0))
    if "Enemy ATK up" in labels:
        m = _plain_take(remaining, r"×[\d.]+")
        if m:
            swap("Enemy ATK up", "Enemy ATK " + m.group(0))
    if "Enemy DEF up" in labels:
        m = _plain_take(remaining, r"DEF (\+\S+)")
        if m:
            swap("Enemy DEF up", "Enemy DEF " + m.group(1))
    if "Enemy damage reduction" in labels:
        m = _plain_take(remaining, r"\d+(?:\.\d+)?%")
        if m:
            swap("Enemy damage reduction", "Enemy damage taken −" + m.group(0))
    if "Reduce ATK" in labels:
        m = _plain_take(remaining, r"ATK reduced by .+")
        if m:
            swap("Reduce ATK", m.group(0))
    if "Enrage" in labels:
        m = _plain_take(remaining, r"×[\d.]+")
        if m:
            swap("Enrage", "Enrage: ATK " + m.group(0))
    if "Blind" in labels and _plain_take(remaining, r"Whole board"):
        swap("Blind", "Blinds whole board")
    if "Orbs spawned" in labels:
        count = _plain_take(remaining, r"(\d+) orbs?( each)?")
        if count:
            colors = _plain_take(remaining, _PLAIN_COLORS)
            n = count.group(1)
            if colors and count.group(2):
                swap("Orbs spawned", f"Spawns {n} each of {colors.group(0)}")
            elif colors:
                swap("Orbs spawned", f"Spawns {n} {colors.group(0)} orbs")
            else:
                swap("Orbs spawned", f"Spawns {n} orbs")
            if colors and "Bomb" in colors.group(0) and "Bombs" in labels:
                labels.remove("Bombs")
    if "Roulette" in labels:
        count = _plain_take(remaining, r"(\d+) orbs?")
        place = _plain_take(remaining, r"(?:Top|Bottom) row")
        label = f"{count.group(1)} roulette orbs" if count else "Roulette"
        if place:
            label += " on " + place.group(0).lower()
        swap("Roulette", label)

    line = _compose_text_plain_base(labels, remaining)
    m = re.fullmatch(r"(.*?) \((.*)\)", line, re.S)
    if m:
        line = f"{m.group(1)}: {m.group(2)}"
    if turns:
        n = turns.group(1)
        line += f" ({n} {'turn' if n == '1' else 'turns'})"
    return line


# --- plain-English action lines: tidy ---
_compose_text_tidy_base = _compose_text


def _compose_text(tags, details):
    line = _compose_text_tidy_base(tags, details)
    line = re.sub(r"^Reduce ATK: (ATK )", r"\1", line)
    line = re.sub(r"^Jammers: Jammer(?= \(|$)", "Jammers", line)
    return line


# --- plain-English action lines: Reduce RCV ---
_compose_text_rcv_plain_base = _compose_text


def _rcv_percent(multiplier):
    pct = (Decimal(1) - Decimal(multiplier)) * 100
    return format(pct.normalize(), "f")


def _compose_text(tags, details):
    line = _compose_text_rcv_plain_base(tags, details)
    line = re.sub(r"^RCV halved\b", "Reduce RCV by 50%", line)
    line = re.sub(r"^RCV ×(0?\.\d+)\b", lambda m: f"Reduce RCV by {_rcv_percent(m.group(1))}%", line)
    return line

# --- damage cap: who it applies to ---
_CAP_TARGETS = ("on subs", "on all team members")
_CAP_COUNT_RE = re.compile(r"(ランダム)?(?:味方)?(\d+)体(?:の)?(?:ダメージ)?上限")


def _cap_target(text):
    text = normalize_text(text or "")
    if not re.search(r"上限値|ダメージ上限", text):
        return None
    if "サブ" in text:
        return "on subs"
    if re.search(r"全員|味方全体", text):
        return "on all team members"
    m = _CAP_COUNT_RE.search(text)
    if m:
        n = int(m.group(2))
        noun = "team member" if n == 1 else "team members"
        return f"on {n} random {noun}" if m.group(1) else f"on {n} {noun}"
    return None


def _is_cap_target(detail):
    return detail in _CAP_TARGETS or bool(
        re.fullmatch(r"on \d+ (?:random )?team members?", detail or "")
    )


_extract_details_captarget_base = extract_details


def extract_details(text, *args, **kwargs):
    details = _extract_details_captarget_base(text, *args, **kwargs)
    target = _cap_target(text)
    if target and target not in details:
        details = list(details) + [target]
    return details


_compose_text_captarget_base = _compose_text


def _compose_text(tags, details):
    target = next((d for d in details if _is_cap_target(d)), None)
    rest = [d for d in details if not _is_cap_target(d)]
    line = _compose_text_captarget_base(tags, rest)
    if target:
        line = re.sub(r"(Damage cap set to [^\s,(]+)", rf"\1 {target}", line, count=1)
    return line

# --- shield-break timing ---
_parse_timing_shield_base = parse_timing


def parse_timing(timing_jp, order=None):
    text = normalize_text(timing_jp or "")
    if re.search(r"シールド(?:全)?破壊時", text):
        return {"kind": "shield_break", "label": "When no shields remain"}
    return _parse_timing_shield_base(timing_jp, order)

# --- created-orb moves read "Create N <type> orbs" ---
_extract_details_orbs_base = extract_details
_WEAKEN_COUNT = re.compile(r"ドロップを?(\d+)個を?弱(?:体)?化|弱体化ドロップを?(\d+)個")


def extract_details(*args, **kwargs):
    details = _extract_details_orbs_base(*args, **kwargs)
    if not isinstance(details, list):
        return details
    text = next((v for v in list(args) + list(kwargs.values()) if isinstance(v, str)), "")
    m = _WEAKEN_COUNT.search(normalize_text(text))
    if m and not any(re.fullmatch(r"\d+ orbs", str(d)) for d in details):
        details = details + [f"{m.group(1) or m.group(2)} orbs"]
    return details


_compose_text_orbs_base = _compose_text


def _compose_text(tags, details):
    text = _compose_text_orbs_base(tags, details)
    if not isinstance(text, str):
        return text
    text = re.sub(r"\bWeaken (\d+) orbs\b", r"Create \1 weakened orbs", text)
    text = re.sub(r"\bBombs, Spawns (\d+) orbs\b", r"Create \1 bomb orbs", text)
    text = re.sub(r"\bSpawns (\d+) Bomb orbs\b", r"Create \1 bomb orbs", text)
    return text

# --- amounts and places: combo reduction, clouds, roulette, ATK targets ---
_extract_details_place_base = extract_details
_COMBO_DOWN = re.compile(r"(\d+)\s*コンボ(?:減算|減少)")
_ATK_TARGET = re.compile(r"(ランダム)?(?<!\d)(\d+)体(?:を|の)?攻撃力")
_SIZE_ANY = re.compile(r"(\d+)\s*[×xX✕✖]\s*(\d+)")
_PLACES = (
    (r"最上段", "Top row"), (r"最下段", "Bottom row"),
    (r"左端?縦1列", "Leftmost column"), (r"右端?縦1列", "Rightmost column"),
    (r"ランダム(?:な)?横1列", "Random row"), (r"ランダム(?:な)?縦1列", "Random column"),
    (r"左上", "Top-left"), (r"右上", "Top-right"), (r"左下", "Bottom-left"), (r"右下", "Bottom-right"),
    (r"四隅", "Corners"), (r"横1列", "1 row"), (r"縦1列", "1 column"),
)
_PLACE_PHRASE = {
    "Top row": "top row", "Bottom row": "bottom row",
    "Leftmost column": "leftmost column", "Rightmost column": "rightmost column",
    "Random row": "a random row", "Random column": "a random column",
    "Top-left": "top-left square", "Top-right": "top-right square",
    "Bottom-left": "bottom-left square", "Bottom-right": "bottom-right square",
    "Corners": "4 corners", "1 row": "a row", "1 column": "a column",
}
_ATK_TARGET_DETAIL = re.compile(r"on (?:\d+ (?:random )?team members?|both leaders)")


def extract_details(*args, **kwargs):
    details = _extract_details_place_base(*args, **kwargs)
    if not isinstance(details, list):
        return details
    raw = next((v for v in list(args) + list(kwargs.values()) if isinstance(v, str)), "")
    raw = re.sub(r"^\s*[\u2460-\u2473\u24eb-\u24f4\u3251-\u325f]\s*", "", raw)
    text = normalize_text(raw)
    details = [d for d in details if d != "All colors"]
    m = _COMBO_DOWN.search(text)
    if m and f"{m.group(1)} combos" not in details:
        details.append(f"{m.group(1)} combos")
    for seg in re.split(r"[+＋/／\s]", text):
        if not re.search(r"雲|ルーレット", seg):
            continue
        if "雲" in seg and not any(re.fullmatch(r"\d+×\d+", str(d)) for d in details):
            size = _SIZE_ANY.search(seg)
            if size:
                details.append(f"{size.group(1)}×{size.group(2)}")
        place = next((name for pat, name in _PLACES if re.search(pat, seg)), None)
        if place and place not in details:
            details.append(place)
        break
    if "攻撃力" in text and re.search(r"激減|減少|低下", text):
        t = _ATK_TARGET.search(text)
        target = None
        if t:
            n = int(t.group(2))
            noun = "team member" if n == 1 else "team members"
            target = f"on {n} random {noun}" if t.group(1) else f"on {n} {noun}"
        elif "リダフレ" in text or "リーダーとフレンド" in text:
            target = "on both leaders"
        if target and target not in details:
            details.append(target)
    return details


_compose_text_place_base = _compose_text
_CLOUD_HEAD = re.compile(r"\b(\d+×\d+ clouds|Clouds)\b")
_ROULETTE_HEAD = re.compile(r"\b(\d+ roulette orbs?|Roulette)\b")
_ATK_HEAD = re.compile(r"(ATK (?:reduced by [\d.]+%|greatly reduced \(percentage unspecified\)))")


def _compose_text(tags, details):
    tags = list(tags)
    details = [d for d in details if d != "All colors"]
    if "Combo reduction" in tags:
        n = next((d for d in details if re.fullmatch(r"\d+ combos", str(d))), None)
        if n:
            details.remove(n)
            tags[tags.index("Combo reduction")] = f"Reduce combos by {n.split()[0]}"
    place = next((d for d in details if d in _PLACE_PHRASE), None)
    head = None
    if place and ("Clouds" in tags or "Roulette" in tags):
        details.remove(place)
        head = _CLOUD_HEAD if "Clouds" in tags else _ROULETTE_HEAD
    target = None
    if "Reduce ATK" in tags and "Damage cap set" not in tags:
        target = next((d for d in details if _ATK_TARGET_DETAIL.fullmatch(str(d))), None)
        if target:
            details.remove(target)
    line = _compose_text_place_base(tags, details)
    if not isinstance(line, str):
        return line
    if head:
        line = head.sub(lambda m: f"{m.group(1)} on {_PLACE_PHRASE[place]}", line, count=1)
    if target:
        line = _ATK_HEAD.sub(lambda m: f"{m.group(1)} {target}", line, count=1)
    return re.sub(r"\b1 roulette orbs\b", "1 roulette orb", line)

# --- random-colour unmatchable, thorn skyfall ---
_extract_details_unmatch_base = extract_details
_RANDOM_UNMATCH = re.compile(r"ランダム(\d+)色(?:が|を)?消せ")
_RANDOM_COLOR_DETAIL = re.compile(r"\d+ random colors?")
_TURNS_DETAIL = re.compile(r"for \d+ turns?")


def extract_details(*args, **kwargs):
    details = _extract_details_unmatch_base(*args, **kwargs)
    if not isinstance(details, list):
        return details
    raw = next((v for v in list(args) + list(kwargs.values()) if isinstance(v, str)), "")
    m = _RANDOM_UNMATCH.search(normalize_text(raw))
    if m:
        n = int(m.group(1))
        d = f"{n} random color" + ("" if n == 1 else "s")
        if d not in details:
            details.append(d)
    return details


_compose_text_unmatch_base = _compose_text


def _compose_text(tags, details):
    details = list(details)
    rc = None
    if "Unmatchable" in tags:
        rc = next((d for d in details if _RANDOM_COLOR_DETAIL.fullmatch(str(d))), None)
        if rc:
            details.remove(rc)
    line = _compose_text_unmatch_base(tags, details)
    if not isinstance(line, str):
        return line
    if rc:
        line = re.sub(r"\bUnmatchable\b(?!:)", f"Unmatchable: {rc}", line, count=1)
    if "Thorn orbs" in tags and any(_TURNS_DETAIL.fullmatch(str(d)) for d in details):
        line = re.sub(r"\bThorn orbs\b(?! skyfall)", "Thorn orbs skyfall", line, count=1)
    return line


# --- locked bombs: "Create N locked bomb orbs" ---
_compose_text_lockbomb_base = _compose_text


def _compose_text(tags, details):
    locked = "Locks" in tags and "Bombs" in tags and "Orbs spawned" in tags
    if locked:
        tags = type(tags)(t for t in tags if t != "Locks")
    text = _compose_text_lockbomb_base(tags, details)
    if locked and isinstance(text, str):
        text = re.sub(r"\bCreate (\d+) bomb orbs\b", r"Create \1 locked bomb orbs", text)
    return text


# --- 999-turn status shield, "X orbs skyfall" wording, shield HP ---
_extract_details_shieldhp_base = extract_details
_STATUS_999 = re.compile(r"999ターン\W{0,2}状態異常無効|状態異常無効\W{0,2}999ターン")
_SHIELD_HP = re.compile(r"シールド[^ダ]{0,12}?[（(](?:HP)?\s*([\d,.]+(?:兆|億|万))[）)]")
_SHIELD_HP_DETAIL = re.compile(r"shield HP (\S+)")


def extract_details(*args, **kwargs):
    details = _extract_details_shieldhp_base(*args, **kwargs)
    if not isinstance(details, list):
        return details
    raw = normalize_text(next((v for v in list(args) + list(kwargs.values()) if isinstance(v, str)), ""))
    # 999 turns is dropped for permanent buffs, but a status shield states it
    if _STATUS_999.search(raw) and "for 999 turns" not in details:
        details.append("for 999 turns")
    m = _SHIELD_HP.search(raw)
    if m:
        amount = parse_japanese_number(m.group(1).replace(",", ""))
        if amount:
            details.append(f"shield HP {format_number(amount)}")
    return details


_compose_text_shieldhp_base = _compose_text
_SKYFALL_COLORS = re.compile(r"\bSkyfall increase: ([A-Z][a-z]+(?: [a-z]+)?(?:, [A-Z][a-z]+(?: [a-z]+)?)*)")


def _compose_text(tags, details):
    details = list(details)
    hp = next((d for d in details if _SHIELD_HP_DETAIL.fullmatch(str(d))), None)
    if hp:
        details.remove(hp)
    line = _compose_text_shieldhp_base(tags, details)
    if not isinstance(line, str):
        return line
    line = re.sub(r"\bSuper blind, Skyfall increase\b", "Super blind orbs skyfall", line)
    line = _SKYFALL_COLORS.sub(lambda m: " and ".join(m.group(1).split(", ")) + " orbs skyfall", line)
    if hp:
        value = _SHIELD_HP_DETAIL.fullmatch(hp).group(1)
        line = re.sub(r"\bGenerate (\d+) shields?\b",
                      lambda m: m.group(0) + (f" ({value} HP)" if m.group(1) == "1" else f" ({value} HP each)"),
                      line, count=1)
    return line


# --- turn timer amounts and countdown hits ---
_TIMER_RE = re.compile(r"行動ターン.{0,4}?(\d+)\s*[→➡]\s*(\d+)")
_COUNTDOWN_HIT_RE = re.compile(r"(\d+)(?:[,、]\d+)*の?カウントダウン|(\d+)からのカウントダウン|(\d+)カウント後")
_TIMER_DETAIL_RE = re.compile(r"^turn timer (\d+)→(\d+)$")
_COUNTDOWN_DETAIL_RE = re.compile(r"^(\d+)-turn countdown$")

_extract_details_timer_base = extract_details


def extract_details(*args, **kwargs):
    details = list(_extract_details_timer_base(*args, **kwargs) or [])
    raw = args[0] if args else kwargs.get("text_jp", kwargs.get("text", ""))
    m = _TIMER_RE.search(normalize_text(str(raw or "")))
    if m:
        d = f"turn timer {m.group(1)}→{m.group(2)}"
        if d not in details:
            details.append(d)
    return details


def _countdown_count(text):
    m = _COUNTDOWN_HIT_RE.search(normalize_text(str(text or "")))
    if not m:
        return None
    return int(next(x for x in m.groups() if x))


_compose_text_timer_base = _compose_text


def _compose_text(tags, details):
    tags = list(tags or [])
    details = list(details or [])
    if "Countdown lethal" in tags:
        for d in details:
            m = _COUNTDOWN_DETAIL_RE.match(str(d))
            if m:
                kind = "Lethal" if "lethal" in details else "Big"
                return f"{kind} hit after a {m.group(1)}-turn countdown"
    timer = None
    rest = []
    for d in details:
        m = _TIMER_DETAIL_RE.match(str(d))
        if m:
            timer = m
        else:
            rest.append(d)
    text = _compose_text_timer_base(tags, rest)
    if timer and "Enemy turn timer change" in tags:
        phrase = f"Enemy turn timer changes from {timer.group(1)} to {timer.group(2)}"
        if "Enemy turn timer change" in (text or ""):
            text = text.replace("Enemy turn timer change", phrase, 1)
        else:
            text = f"{text}, {phrase}" if text else phrase
    return text


_annotate_action_countdown_base = annotate_action


def annotate_action(action, *args, **kwargs):
    result = _annotate_action_countdown_base(action, *args, **kwargs)
    count = _countdown_count(action.get("text_jp"))
    if count is None:
        return result
    text = normalize_text(str(action.get("text_jp") or ""))
    details = [f"{count}-turn countdown"] + (["lethal"] if "即死" in text else [])
    result = dict(result)
    result["tags"] = ["Countdown lethal"]
    result["details"] = details
    result["text"] = _compose_text(result["tags"], details)
    if "critical" in result:
        result["critical"] = True
    if result.get("timing_kind") == "preemptive" and not normalize_text(str(action.get("timing_jp") or "")):
        result["timing_kind"] = "turn"
        result["when"] = f"Turn {count + 1}"
    return result
