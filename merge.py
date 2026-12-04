"""Merge annotated source records for one dungeon."""

from __future__ import annotations

from collections import defaultdict
import re
from typing import Any

from glossary import (
    annotate_record,
    english_trait,
    extract_details,
    extract_tags,
    is_critical,
)
from rules import apply_rules


PRIMARY_ORDER = ("gamewith", "appmedia", "altema", "game8")
FILL_ORDER = ("gamewith", "appmedia", "altema", "game8")
PART_NAMES = {"部位": "Part", "翼": "Wing", "聖鳥": "Holy bird", "左部位": "Left part", "右部位": "Right part"}
ROULETTE_ORB_COLORS = frozenset(
    {"Fire", "Water", "Wood", "Light", "Dark", "Heart", "Jammer", "Bomb"}
)
BOARD_CHANGE_TAGS = frozenset({"Board change", "Full-board change", "Orb change"})


def _consolidate_roulette_variants(
    variants: dict[
        tuple[tuple[str, str | None], tuple[str, ...]], set[str]
    ],
) -> dict[tuple[tuple[str, str | None], tuple[str, ...]], set[str]]:
    consolidated = {key: set(sources) for key, sources in variants.items()}
    for (when_key, details), sources in list(consolidated.items()):
        if ("Bottom row" in details) == ("6 orbs" in details):
            continue
        counterpart_location = "6 orbs" if "Bottom row" in details else "Bottom row"
        base_details = tuple(
            detail for detail in details if detail not in {"Bottom row", "6 orbs"}
        )
        counterpart_key = (
            when_key,
            (*base_details, counterpart_location),
        )
        if counterpart_key not in consolidated:
            continue
        canonical_key = (
            when_key,
            (*base_details, "Bottom row", "6 orbs"),
        )
        merged_sources = sources | consolidated[counterpart_key]
        consolidated.pop((when_key, details), None)
        consolidated.pop(counterpart_key, None)
        consolidated[canonical_key] = (
            consolidated.get(canonical_key, set()) | merged_sources
        )

    def specificity(color_set: frozenset[str] | None) -> int:
        return (
            len(color_set)
            if color_set is not None
            else len(ROULETTE_ORB_COLORS) + 1
        )

    while True:
        groups: dict[
            tuple[tuple[str, str | None], tuple[str, ...]],
            list[
                tuple[
                    tuple[tuple[str, str | None], tuple[str, ...]],
                    frozenset[str] | None,
                ]
            ],
        ] = defaultdict(list)
        for key in consolidated:
            when_key, details = key
            color_detail = next(
                (
                    detail
                    for detail in details
                    if detail == "All colors"
                    or (
                        set(detail.split(", ")) <= ROULETTE_ORB_COLORS
                        and detail.split(", ")[0] in ROULETTE_ORB_COLORS
                    )
                ),
                None,
            )
            if color_detail is None:
                continue
            color_set = (
                None
                if color_detail == "All colors"
                else frozenset(color_detail.split(", "))
            )
            base_details = tuple(
                detail for detail in details if detail != color_detail
            )
            groups[(when_key, base_details)].append((key, color_set))

        merged_subset = False
        for variants_in_group in groups.values():
            for source_key, source_colors in variants_in_group:
                candidates = []
                for target_key, target_colors in variants_in_group:
                    if target_key == source_key:
                        continue
                    if target_colors is None:
                        includes_source = source_colors is not None
                    else:
                        includes_source = (
                            source_colors is not None
                            and source_colors <= target_colors
                        )
                    if includes_source:
                        candidates.append((target_key, target_colors))
                if not candidates:
                    continue

                smallest_size = min(specificity(colors) for _, colors in candidates)
                nearest = [
                    key
                    for key, colors in candidates
                    if specificity(colors) == smallest_size
                ]
                if len(nearest) != 1:
                    continue
                target_key = nearest[0]
                consolidated[target_key].update(consolidated.pop(source_key))
                merged_subset = True
                break
            if merged_subset:
                break
        if not merged_subset:
            break
    return consolidated


def _consolidate_preferred_variants(
    tag: str,
    variants: dict[
        tuple[tuple[str, str | None], tuple[str, ...]], set[str]
    ],
) -> dict[tuple[tuple[str, str | None], tuple[str, ...]], set[str]]:
    if tag in BOARD_CHANGE_TAGS and variants:
        by_details: dict[
            tuple[str, ...], list[tuple[tuple[str, str | None], tuple[str, ...]]]
        ] = defaultdict(list)
        for key in variants:
            by_details[key[1]].append(key)
        discarded = set()
        for keys in by_details.values():
            priority = {key: _board_change_timing_priority(key[0]) for key in keys}
            highest = max(priority.values())
            if highest > 1:
                discarded.update(key for key in keys if priority[key] < highest)
        variants = {
            key: sources for key, sources in variants.items() if key not in discarded
        }

    if tag in {"Unmatchable", "Attribute absorb"}:
        groups: dict[
            tuple[tuple[str, str | None], tuple[str, ...]],
            list[tuple[tuple[tuple[str, str | None], tuple[str, ...]], bool]],
        ] = defaultdict(list)
        for key in variants:
            timing, details = key
            colors = tuple(detail for detail in details if _is_color_detail(detail))
            base_details = tuple(
                detail for detail in details if not _is_color_detail(detail)
            )
            groups[(timing, base_details)].append((key, bool(colors)))
        for group in groups.values():
            specific = [key for key, has_colors in group if has_colors]
            if len(specific) == 1:
                for key, has_colors in group:
                    if not has_colors:
                        variants.pop(key, None)

    return variants


def _prioritize_puzzle_test_failure(
    variants_by_entity: dict[
        str, dict[tuple[tuple[str, str | None], tuple[str, ...]], set[str]]
    ],
) -> dict[tuple[tuple[str, str | None], tuple[str, ...]], set[str]]:
    variants: dict[
        tuple[tuple[str, str | None], tuple[str, ...]], set[str]
    ] = defaultdict(set)
    for entity_variants in variants_by_entity.values():
        has_explicit_failure = any(
            timing == ("label", "Puzzle test failed")
            for timing, _ in entity_variants
        )
        for key, sources in entity_variants.items():
            timing = key[0]
            is_combo_failure = (
                timing[0] == "label"
                and bool(
                    timing[1]
                    and re.fullmatch(r"If \d+ or fewer combos", timing[1])
                )
            )
            if has_explicit_failure and is_combo_failure:
                continue
            variants[key].update(sources)
    return dict(variants)


def _fold_random_into_numbered(variants):
    # a numbered move in one source and the same move in another's random set are one move
    random_key = ("label", "One at random")
    folded = {key: set(sources) for key, sources in variants.items()}
    for key in list(folded):
        if key not in folded or key[0] != random_key:
            continue
        matches = [
            other
            for other in folded
            if other[0][0] == "action" and other[1] == key[1]
        ]
        if len(matches) == 1:
            folded[key].update(folded.pop(matches[0]))
    return folded


def _fold_unspecified_amounts(variants):
    # an unspecified amount yields to a stated one at the same timing
    folded = {key: set(sources) for key, sources in variants.items()}
    for key in list(folded):
        if key not in folded:
            continue
        timing, details = key
        vague = [i for i, detail in enumerate(details) if "unspecified" in detail]
        if len(vague) != 1:
            continue
        i = vague[0]
        matches = [
            other
            for other in folded
            if other != key
            and other[0] == timing
            and len(other[1]) == len(details)
            and "unspecified" not in other[1][i]
            and all(a == b for j, (a, b) in enumerate(zip(other[1], details)) if j != i)
        ]
        if len(matches) == 1:
            folded[matches[0]].update(folded.pop(key))
    folded = _settle_unspecified_keys(folded)
    return _fold_random_into_numbered(folded)


def _prefer_source_consensus(
    variants_by_entity: dict[
        str, dict[tuple[tuple[str, str | None], tuple[str, ...]], set[str]]
    ],
) -> dict[
    str, dict[tuple[tuple[str, str | None], tuple[str, ...]], set[str]]
]:
    preferred = {}
    for entity, variants in variants_by_entity.items():
        variants = _fold_unspecified_amounts(variants)
        by_timing: dict[
            tuple[str, str | None],
            list[tuple[tuple[str, str | None], tuple[str, ...]]],
        ] = defaultdict(list)
        for key in variants:
            by_timing[key[0]].append(key)

        discarded = set()
        for keys in by_timing.values():
            if len(keys) < 2:
                continue
            counts = {key: len(variants[key]) for key in keys}
            most_sources = max(counts.values())
            leaders = [key for key, count in counts.items() if count == most_sources]
            if most_sources >= 2 and len(leaders) == 1:
                discarded.update(key for key in keys if key != leaders[0])

        preferred[entity] = {
            key: sources for key, sources in variants.items() if key not in discarded
        }
    return preferred


def _board_change_timing_priority(key: tuple[str, str | None]) -> int:
    kind, value = key
    if kind == "label" and (
        value == "Preemptive"
        or bool(value and re.fullmatch(r"Below \d+% HP", value))
    ):
        return 3
    if kind == "label" and value not in {"Unknown timing", "Normal action"}:
        return 2
    if kind in {"action", "first_action", "sequence"} or (
        kind == "label" and value and value.startswith("Normal action")
    ):
        return 1
    return 0


def _is_color_detail(detail: str) -> bool:
    colors = ROULETTE_ORB_COLORS
    return detail == "All colors" or (
        bool(detail)
        and all(color in colors for color in detail.split(", "))
    )


def merge_dungeon(
    manifest_entry: dict[str, Any],
    source_records: dict[str, dict[str, Any]],
    card_names: dict[str, str],
) -> tuple[dict[str, Any], dict[str, list[Any]]]:
    if not source_records:
        raise ValueError(f"{manifest_entry['slug']}: no saved source pages were found")

    records = {name: annotate_record(record) for name, record in source_records.items()}
    requested_primary = manifest_entry.get("primary")
    if requested_primary:
        if requested_primary not in records:
            raise ValueError(
                f"{manifest_entry['slug']}: primary source {requested_primary!r} has no saved page"
            )
        primary = requested_primary
    else:
        primary = next(name for name in PRIMARY_ORDER if name in records)

    diagnostics: dict[str, list[Any]] = {
        "untagged_lines": [],
        "unmatched_enemies": [],
        "unnamed_cards": [],
        "hp_disagreements": [],
        "hit_disagreements": [],
        "single_source_tags": [],
        "must_counter_misses": [],
        "untranslated_rules": [],
        "untranslated_parts": [],
        "untranslated_traits": [],
    }

    floor_maps = {
        source: {floor.get("number"): floor for floor in record.get("floors", [])}
        for source, record in records.items()
    }
    floor_keys = list(floor_maps[primary])
    for source, floors in floor_maps.items():
        for number in floors:
            if number not in floor_keys:
                floor_keys.append(number)

    merged_floors: list[dict[str, Any]] = []
    for number in floor_keys:
        source_floors = {
            source: floors[number]
            for source, floors in floor_maps.items()
            if number in floors
        }
        primary_floor = source_floors.get(primary, {})
        primary_enemies = primary_floor.get("enemies", [])
        appear = primary_floor.get("appear")
        if appear is None:
            appear = next(
                (
                    floor.get("appear")
                    for floor in source_floors.values()
                    if floor.get("appear") is not None
                ),
                None,
            )
        one_of = bool(appear == 1 and len(primary_enemies) > 1)
        matched: dict[int, dict[str, dict[str, Any]]] = {
            index: {} for index in range(len(primary_enemies))
        }

        for source, floor in source_floors.items():
            if source == primary:
                continue
            matches, unmatched_primary, unmatched_other = _match_enemies(
                primary_enemies, floor.get("enemies", [])
            )
            for index, enemy in matches.items():
                matched[index][source] = enemy
            for enemy in unmatched_primary:
                diagnostics["unmatched_enemies"].append(
                    {
                        "source": source,
                        "floor": number,
                        "name_jp": enemy.get("name_jp", ""),
                        "message": "primary enemy has no matching enemy",
                    }
                )
            for enemy in unmatched_other:
                diagnostics["unmatched_enemies"].append(
                    {
                        "source": source,
                        "floor": number,
                        "name_jp": enemy.get("name_jp", ""),
                        "message": "source enemy has no matching primary enemy",
                    }
                )

        enemy_entity_by_source: dict[str, dict[int, str]] = defaultdict(dict)
        entity_names: dict[str, str] = {}
        primary_entities: set[str] = set()
        for index, enemy in enumerate(primary_enemies):
            entity = f"primary:{index}"
            primary_entities.add(entity)
            card = enemy.get("card")
            entity_names[entity] = (
                card_names.get(str(card)) if card is not None else None
            ) or enemy.get("name_jp", "Unknown enemy")
            enemy_entity_by_source[primary][id(enemy)] = entity
            for source, candidate in matched[index].items():
                enemy_entity_by_source[source][id(candidate)] = entity

        tags_by_source: dict[str, set[str]] = defaultdict(set)
        details_by_tag: dict[str, list[str]] = defaultdict(list)
        trait_details_by_tag: dict[str, list[str]] = defaultdict(list)
        entities_by_tag: dict[str, set[str]] = defaultdict(set)
        variants_by_entity_tag: dict[
            str,
            dict[
                str,
                dict[tuple[tuple[str, str | None], tuple[str, ...]], set[str]],
            ],
        ] = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
        for source, floor in source_floors.items():
            for enemy_index, enemy in enumerate(floor.get("enemies", [])):
                entity = enemy_entity_by_source[source].get(id(enemy))
                if entity is None:
                    entity = f"{source}:{enemy_index}"
                    card = enemy.get("card")
                    entity_names[entity] = (
                        card_names.get(str(card)) if card is not None else None
                    ) or enemy.get("name_jp", "Unknown enemy")
                timing_kinds = {
                    action.get("timing_kind") for action in enemy.get("actions", [])
                }
                has_puzzle_test = (
                    "lesson_pass" in timing_kinds
                    or "lesson_fail" in timing_kinds
                    or {"combo_ge", "combo_le"} <= timing_kinds
                )
                action_interval = _action_interval(enemy)
                for action in enemy.get("actions", []):
                    action_tags = _floor_action_tags(action)
                    tags_by_source[source].update(action_tags)
                    details = [
                        detail
                        for detail in action.get("details", [])
                        if not detail.startswith("at ×")
                    ]
                    detail_text = ", ".join(details)
                    when_key = _semantic_timing(
                        action, has_puzzle_test, action_interval
                    )
                    for tag in action_tags:
                        entities_by_tag[tag].add(entity)
                        tag_details = _floor_tag_details(action, tag, details)
                        variant_key = (when_key, tuple(tag_details))
                        variants_by_entity_tag[tag][entity][variant_key].add(source)
                        tag_text = ", ".join(tag_details)
                        if tag_text:
                            if tag_text not in details_by_tag[tag]:
                                details_by_tag[tag].append(tag_text)
                    if not action.get("text") and action.get("text_jp"):
                        diagnostics["untagged_lines"].append(
                            {
                                "source": source,
                                "floor": number,
                                "card": enemy.get("card"),
                                "enemy_jp": enemy.get("name_jp", ""),
                                "text_jp": action.get("text_jp", ""),
                            }
                        )
                for trait in enemy.get("traits_jp", []):
                    trait_tags = extract_tags(trait)
                    tags_by_source[source].update(trait_tags)
                    for tag in trait_tags:
                        entities_by_tag[tag].add(entity)
                        for detail in extract_details(trait):
                            if detail not in details_by_tag[tag]:
                                details_by_tag[tag].append(detail)
                            if detail not in trait_details_by_tag[tag]:
                                trait_details_by_tag[tag].append(detail)
                    if english_trait(trait) is None:
                        diagnostics["untranslated_traits"].append(
                            {
                                "source": source,
                                "floor": number,
                                "card": enemy.get("card"),
                                "enemy_jp": enemy.get("name_jp", ""),
                                "text_jp": trait,
                            }
                        )

        if manifest_entry["slug"] == "tenkyu-challenge" and number == 3:
            for tags in tags_by_source.values():
                tags.discard("Invulnerable")

        all_tag_names = set().union(*tags_by_source.values()) if tags_by_source else set()
        floor_tags = []
        for tag in sorted(all_tag_names):
            sources = sorted(source for source, tags in tags_by_source.items() if tag in tags)
            details = details_by_tag.get(tag, [])
            details = [
                detail
                for detail in details
                if not any(
                    other.startswith(f"{detail}, ")
                    for other in details
                    if detail.startswith("for ")
                )
            ]
            entity_variants = variants_by_entity_tag.get(tag, {})
            if tag == "Roulette":  # roulette paired before consensus
                entity_variants = {
                    entity: _consolidate_roulette_variants(found)
                    for entity, found in entity_variants.items()
                }
            variants_by_entity = _prefer_source_consensus(entity_variants)
            variant_entities: dict[
                tuple[tuple[str, str | None], tuple[str, ...]], set[str]
            ] = defaultdict(set)
            if tag == "Attribute absorb":
                variants = {}
                for entity, entity_variants in variants_by_entity.items():
                    entity_variants = _consolidate_preferred_variants(
                        tag, entity_variants
                    )
                    for key, variant_sources in entity_variants.items():
                        variants.setdefault(key, set()).update(variant_sources)
                        variant_entities[key].add(entity)
                show_enemy_context = one_of or len(variants_by_entity) > 1
                not_reported_for = (
                    sorted(
                        entity_names[entity]
                        for entity in primary_entities
                        - entities_by_tag.get(tag, set())
                    )
                    if one_of
                    and entities_by_tag.get(tag, set()) <= primary_entities
                    else []
                )
            else:
                variants = _prioritize_puzzle_test_failure(
                    variants_by_entity
                )
                for (when_key, variant_details), variant_sources in list(
                    variants.items()
                ):
                    if when_key != ("puzzle_pass", None):
                        continue
                    matching_keys = [
                        key
                        for key in variants
                        if key[0][0] == "puzzle_pass"
                        and key[0][1] is not None
                        and key[1] == variant_details
                    ]
                    if len(matching_keys) == 1:
                        variants[matching_keys[0]].update(variant_sources)
                        del variants[(when_key, variant_details)]
                if tag == "Roulette":
                    variants = _consolidate_roulette_variants(variants)
                variants = _consolidate_preferred_variants(tag, variants)
                show_enemy_context = False
                not_reported_for = []
            if variants:
                details = list(
                    dict.fromkeys(
                        [
                            ", ".join(variant_details)
                            for _, variant_details in variants
                            if variant_details
                        ]
                        + trait_details_by_tag.get(tag, [])
                    )
                )
                details = [
                    detail
                    for detail in details
                    if not any(
                        other.startswith(f"{detail}, ")
                        for other in details
                        if detail.startswith("for ")
                    )
                ]
            floor_tags.append(
                {
                    "name": tag,
                    "critical": is_critical(tag),
                    "sources": sources,
                    "details": details,
                    "variants": [
                        {
                            "when": _semantic_timing_label(when_key),
                            "details": list(variant_details),
                            "sources": sorted(variant_sources),
                            **(
                                {
                                    "enemies": sorted(
                                        {
                                            entity_names[entity]
                                            for entity in variant_entities[
                                                (when_key, variant_details)
                                            ]
                                        }
                                    )
                                }
                                if tag == "Attribute absorb" and show_enemy_context
                                else {}
                            ),
                        }
                        for (when_key, variant_details), variant_sources in sorted(variants.items(), key=_variant_sort_key)
                    ],
                    **(
                        {"not_reported_for": not_reported_for}
                        if not_reported_for
                        else {}
                    ),
                }
            )
            if len(sources) == 1:
                diagnostics["single_source_tags"].append(
                    {"floor": number, "name": tag, "source": sources[0]}
                )

        enemy_items = []
        for index, primary_enemy in enumerate(primary_enemies):
            candidates = matched[index]
            ordered_candidates = [
                (source, candidates[source])
                for source in FILL_ORDER
                if source in candidates
            ]
            enemy = dict(primary_enemy)
            for field in ("card", "hp", "defense", "parts"):
                if _is_missing(enemy.get(field)):
                    for _, candidate in ordered_candidates:
                        value = candidate.get(field)
                        if not _is_missing(value):
                            enemy[field] = value
                            break

            card = enemy.get("card")
            english_name = card_names.get(str(card)) if card is not None else None
            if not english_name:
                diagnostics["unnamed_cards"].append(
                    {
                        "source": primary,
                        "floor": number,
                        "card": card,
                        "name_jp": enemy.get("name_jp", ""),
                    }
                )
            translated_parts = []
            for part in enemy.get("parts", []):
                name_jp = part.get("name_jp", "")
                name = PART_NAMES.get(name_jp)
                if not name:
                    diagnostics["untranslated_parts"].append(
                        {
                            "source": primary,
                            "floor": number,
                            "card": card,
                            "enemy_jp": enemy.get("name_jp", ""),
                            "name_jp": name_jp,
                        }
                    )
                    name = name_jp
                translated_parts.append({**part, "name": name})

            enemy_items.append(
                {
                    "name": english_name or enemy.get("name_jp", ""),
                    "name_jp": enemy.get("name_jp", ""),
                    "card": card,
                    "hp": enemy.get("hp"),
                    "defense": enemy.get("defense"),
                    "parts": translated_parts,
                    "traits": [
                        trait
                        for item in enemy.get("traits_jp", [])
                        if (trait := english_trait(item)) is not None
                    ],
                    "actions": [
                        {
                            "when": action.get("when", "Unknown timing"),
                            "already_enraged": action.get("already_enraged", False),
                            "timing_kind": action.get("timing_kind"),
                            "text": action.get("text", ""),
                            "tags": action.get("tags", []),
                            "hit": action.get("hit"),
                            "enraged": action.get("enraged", False),
                            "details": action.get("details", []),
                            "text_jp": action.get("text_jp", ""),
                            "timing_jp": action.get("timing_jp", ""),
                            "order": action.get("order"),
                            "source": action_source,
                        }
                        for action, action_source in _with_extra_actions(enemy, primary, ordered_candidates)
                    ],
                }
            )

            for source, candidate in candidates.items():
                left, right = enemy.get("hp"), candidate.get("hp")
                if left is not None and right is not None and _differs_over_one_percent(left, right):
                    diagnostics["hp_disagreements"].append(
                        {
                            "floor": number,
                            "source": source,
                            "name_jp": enemy.get("name_jp", ""),
                            "primary_hp": left,
                            "source_hp": right,
                        }
                    )

        invade_floor_numbers = sorted(
            {
                floor_number
                for floor in source_floors.values()
                for floor_number in floor.get("invade_floors", [])
            }
        )
        merged_floors.append(
            {
                "number": number,
                "invade_floors": invade_floor_numbers,
                "appear": appear,
                "one_of": one_of,
                "halves_max_hp": "Max HP halved" in all_tag_names,
                "tags": floor_tags,
                "enemies": enemy_items,
            }
        )

    for number in floor_keys:
        per_source_max = {}
        for source, floor_map in floor_maps.items():
            floor = floor_map.get(number)
            hits = [
                action["hit"]
                for enemy in floor.get("enemies", [])
                for action in enemy.get("actions", [])
                if action.get("hit") is not None
            ] if floor else []
            if hits:
                per_source_max[source] = max(hits)
        values = list(per_source_max.values())
        base = per_source_max.get(primary, values[0] if values else None)
        if base is not None and any(
            _differs_over_one_percent(base, value)
            for source, value in per_source_max.items()
            if source != primary
        ):
            diagnostics["hit_disagreements"].append(
                {"floor": number, "hits_by_source": per_source_max}
            )

    primary_rules = records[primary].get("rules", {})
    rules = {
        "battles": primary_rules.get("battles"),
        "stamina": primary_rules.get("stamina"),
        "lines_jp": primary_rules.get("lines_jp", []),
        "notes": [],
    }
    merged = {
        "slug": manifest_entry["slug"],
        "name_en": manifest_entry["name_en"],
        "name_jp": manifest_entry["name_jp"],
        "primary": primary,
        "rules": rules,
        "floors": merged_floors,
    }
    apply_rules(merged, records, diagnostics)
    diagnostics["unnamed_cards"].sort(
        key=lambda item: (item["source"], item["floor"] or 0, item["card"] or 0)
    )
    diagnostics["untranslated_parts"].sort(
        key=lambda item: (
            item["source"],
            item["floor"] or 0,
            item["card"] or 0,
            item["name_jp"],
        )
    )
    return merged, diagnostics


CONDITIONAL_KINDS = {
    "hp_below", "on_death", "on_super_resolve", "part_break",
    "all_parts_break", "remaining_eq", "remaining_le",
}


def _conditional_key(action):
    kind = action.get("timing_kind")
    if kind not in CONDITIONAL_KINDS:
        return None
    if kind in {"remaining_eq", "remaining_le"}:
        return ("remaining", None)
    if kind == "hp_below":
        return (kind, action.get("when"))
    return (kind, None)


def _with_extra_actions(enemy, primary, ordered_candidates):
    # moves at a condition the primary never lists come from the other sources
    own = list(enemy.get("actions", []))
    pairs = [(action, primary) for action in own]
    taken = {key for action in own if (key := _conditional_key(action))}
    seen = {(action.get("text"), action.get("hit")) for action in own}
    seen_texts = {action.get("text") for action in own}
    seen_hits = {action.get("hit") for action in own if action.get("hit") is not None}
    for source, candidate in ordered_candidates:
        groups = {}
        for action in candidate.get("actions", []):
            key = _conditional_key(action)
            if key is None or key in taken or not action.get("text"):
                continue
            groups.setdefault(key, []).append(action)
        found = set()
        for key, group in groups.items():
            marks = [(a.get("text"), a.get("hit")) for a in group]
            # every move already listed elsewhere: the same moves under a disputed timing
            # a hit may sit on its own line in one source and on an effect line in another
            if all(a.get("text") in seen_texts and (a.get("hit") is None or a.get("hit") in seen_hits)
                   for a in group):
                continue
            kept = set()
            for a, mk in zip(group, marks):
                if mk in kept:
                    continue
                kept.add(mk)
                pairs.append((a, source))
            seen |= kept
            seen_texts |= {a.get("text") for a in group}
            seen_hits |= {a.get("hit") for a in group if a.get("hit") is not None}
            found.add(key)
        taken |= found
    return pairs


def _action_interval(enemy: dict[str, Any]) -> int:
    for trait in enemy.get("traits_jp", []):
        match = re.search(r"(\d+)\s*ターン行動", trait)
        if match:
            return int(match.group(1))
    return 1


def _semantic_timing(
    action: dict[str, Any],
    has_puzzle_test: bool,
    action_interval: int,
) -> tuple[str, str | None]:
    kind = action.get("timing_kind")
    when = action.get("when", "Unknown timing")
    if kind in {"lesson_pass", "after_lesson"}:
        return "puzzle_pass", None
    if kind == "combo_ge" and has_puzzle_test:
        match = re.search(r"If (\d+)\+ combos", when)
        return "puzzle_pass", match.group(1) if match else None
    if kind == "first_action":
        return "action", "1"
    if kind == "sequence":
        order = action.get("order")
        if order is not None:
            return "action", str(order)
    if kind == "normal":
        match = re.fullmatch(r"Normal action (\d+)", when)
        if match:
            return "action", match.group(1)
    if kind in {"nth_action", "turn"}:
        match = re.search(r"(?:Action|Turn) (\d+)", when)
        if match:
            if kind == "nth_action" or action_interval == 1:
                return "action", match.group(1)
            return "turn", match.group(1)
    return "label", when


def _semantic_timing_label(key: tuple[str, str | None]) -> str:
    kind, value = key
    if kind == "puzzle_pass":
        return f"Puzzle test passed ({value}+ combos)" if value else "Puzzle test passed"
    if kind == "first_action":
        return "First action"
    if kind == "sequence":
        return f"Action {value}" if value else "Used in order"
    if kind == "action":
        return f"Action {value}"
    if kind == "turn":
        return f"Turn {value}"
    return str(value)


def _is_missing(value: Any) -> bool:
    return value is None or value == []


def _differs_over_one_percent(first: int, second: int) -> bool:
    return abs(first - second) > abs(first) * 0.01


def _match_enemies(
    primary: list[dict[str, Any]], source: list[dict[str, Any]]
) -> tuple[dict[int, dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    matches: dict[int, dict[str, Any]] = {}
    used: set[int] = set()

    for index, enemy in enumerate(primary):
        card = enemy.get("card")
        if card is None:
            continue
        for other_index, candidate in enumerate(source):
            if other_index not in used and candidate.get("card") == card:
                matches[index] = candidate
                used.add(other_index)
                break

    if len(primary) == len(source):
        for index, enemy in enumerate(primary):
            if index in matches:
                continue
            candidate = source[index]
            if index in used:
                continue
            if enemy.get("card") is None or candidate.get("card") is None:
                matches[index] = candidate
                used.add(index)

    unmatched_primary = [
        enemy for index, enemy in enumerate(primary) if index not in matches
    ]
    unmatched_source = [
        enemy for index, enemy in enumerate(source) if index not in used
    ]
    return matches, unmatched_primary, unmatched_source


# --- extra normal actions from other sources ---
_with_extra_actions_conditional_base = _with_extra_actions

_NORMAL_WHEN = re.compile(r"Normal action (\d+)")


def _normal_number(action):
    if action.get("timing_kind") != "normal":
        return None
    m = _NORMAL_WHEN.fullmatch(action.get("when") or "")
    return int(m.group(1)) if m else None


def _normal_groups(actions):
    groups = {}
    for a in actions:
        n = _normal_number(a)
        if n is not None:
            groups.setdefault(n, []).append(a)
    return groups


def _group_tags(group):
    return {t for a in group for t in a.get("tags", [])}


def _with_extra_actions(enemy, primary, ordered_candidates):
    pairs = _with_extra_actions_conditional_base(enemy, primary, ordered_candidates)
    own = _normal_groups(enemy.get("actions", []))
    if not own:
        return pairs
    known = [_group_tags(g) for g in own.values()]
    common = set.intersection(*known)
    numbered = any(a.get("order") is not None for g in own.values() for a in g)
    next_n = max(own) + 1
    added = []
    for source, candidate in ordered_candidates:
        theirs = _normal_groups(candidate.get("actions", []))
        if len(theirs) <= len(known):
            continue
        for n in sorted(theirs):
            group = theirs[n]
            distinctive = _group_tags(group) - common
            if not distinctive or any(distinctive & k for k in known):
                continue
            for a in group:
                copy = dict(a)
                copy["when"] = f"Normal action {next_n}"
                if numbered:
                    copy["order"] = next_n
                added.append((copy, source))
            known.append(_group_tags(group))
            next_n += 1
    if not added:
        return pairs
    own_ids = {id(a) for g in own.values() for a in g}
    last = max((i for i, (a, _) in enumerate(pairs) if id(a) in own_ids), default=len(pairs) - 1)
    return pairs[: last + 1] + added + pairs[last + 1:]


# --- unspecified 激減 becomes 75% after merging ---
import re as _re_greatly

_GREATLY_PLACEHOLDER = _re_greatly.compile(r"greatly reduced \(percentage unspecified\)")


def _finalize_unspecified(value):
    # 激減 with no number means 75%; runs after folding so a stated number still wins
    if isinstance(value, str):
        value = _GREATLY_PLACEHOLDER.sub("reduced by 75%", value)
        return value.replace("Move time greatly reduced", "Move time −75%")
    if isinstance(value, dict):
        return {_finalize_unspecified(k): _finalize_unspecified(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_finalize_unspecified(v) for v in value]
    if isinstance(value, tuple):
        return tuple(_finalize_unspecified(v) for v in value)
    if isinstance(value, set):
        return {_finalize_unspecified(v) for v in value}
    return value


_merge_dungeon_greatly_base = merge_dungeon


def merge_dungeon(*args, **kwargs):
    return _finalize_unspecified(_merge_dungeon_greatly_base(*args, **kwargs))


# --- settle unspecified keys before random fold ---
def _settle_unspecified_keys(variants):
    # after stated numbers have won, a leftover 激減 placeholder is 75%;
    # merge keys that become identical so the random/numbered fold sees them as one move
    settled = {}
    for key, sources in variants.items():
        settled.setdefault(_finalize_unspecified(key), set()).update(sources)
    return settled


# --- action lines take more specific details from the same move on other sites ---
_with_extra_actions_refine_base = _with_extra_actions


def _refine_key(action, interval):
    return (_semantic_timing(action, False, interval), tuple(sorted(action.get("tags", []))))


def _refines(mine, theirs):
    # theirs is the same move, stated more specifically
    if len(theirs) == len(mine):
        changed = False
        for a, b in zip(mine, theirs):
            if a == b:
                continue
            if "unspecified" in a and "unspecified" not in b:
                changed = True
                continue
            return False
        return changed
    if len(theirs) < len(mine) or any("unspecified" in d for d in mine):
        return False
    rest = iter(theirs)
    return all(any(a == b for b in rest) for a in mine)


def _refine_action(action, interval, ordered_candidates):
    key = _refine_key(action, interval)
    mine = list(action.get("details") or [])
    found = {}
    for _source, candidate in ordered_candidates:
        c_interval = _action_interval(candidate)
        for other in candidate.get("actions", []):
            if _refine_key(other, c_interval) != key:
                continue
            if action.get("hit") is not None and other.get("hit") is not None and action["hit"] != other["hit"]:
                continue
            theirs = list(other.get("details") or [])
            if _refines(mine, theirs) and _same_move_name(action, other) and not _bad_extra_detail(action, mine, theirs):
                found.setdefault(tuple(theirs), other)
    if len(found) != 1:
        return action
    other = next(iter(found.values()))
    refined = dict(action)
    refined["details"] = list(other.get("details") or [])
    if other.get("text"):
        refined["text"] = other["text"]
    return refined


def _with_extra_actions(enemy, primary, ordered_candidates):
    pairs = _with_extra_actions_refine_base(enemy, primary, ordered_candidates)
    own_ids = {id(a) for a in enemy.get("actions", [])}
    interval = _action_interval(enemy)
    return [
        (_refine_action(action, interval, ordered_candidates)
         if source == primary and id(action) in own_ids else action, source)
        for action, source in pairs
    ]


# --- refine only the same move name; shields never take orb counts ---
def _move_name(action):
    return (action.get("text") or "").split(" (")[0].strip()


def _same_move_name(mine, other):
    name = _move_name(mine)
    return bool(name) and name == _move_name(other)


def _bad_extra_detail(action, mine, theirs):
    extras = [d for d in theirs if d not in mine]
    shield = any("shield" in t.lower() for t in action.get("tags", []))
    return shield and any(re.fullmatch(r"\d+ orbs", d or "") for d in extras)


# --- full-board orb types count as floor tags ---
_FLOOR_ORB_TYPE_TAGS = {
    "Poison": {"Poison", "Mortal poison"},
    "Bombs": {"Bomb"},
    "Jammers": {"Jammer"},
}


def _floor_action_tags(action):
    # the action line folds Poison/Bombs/Jammers into Full-board change; the floor still warns about them
    tags = list(action.get("tags", []))
    if "Full-board change" not in tags:
        return tags
    colors = {c.strip() for d in action.get("details", []) for c in str(d).split(",")}
    for tag, names in _FLOOR_ORB_TYPE_TAGS.items():
        if names & colors and tag not in tags:
            tags.append(tag)
    return tags


# --- folded orb-type floor tags show only their own orb type ---
def _floor_tag_details(action, tag, details):
    # Poison/Bombs/Jammers added back from a full-board change show only their own orb type
    names = _FLOOR_ORB_TYPE_TAGS.get(tag)
    own = action.get("tags", [])
    if not names or tag in own or "Full-board change" not in own:
        return details
    out = []
    for d in details:
        kept = ", ".join(c.strip() for c in str(d).split(",") if c.strip() in names)
        if kept and kept not in out:
            out.append(kept)
    return out


# --- refine: generated lines share a move name ---
_same_move_name_plain_base = _same_move_name


def _generated_text(action):
    from glossary import _compose_text
    text = action.get("text") or ""
    return bool(text) and text == _compose_text(list(action.get("tags") or []), list(action.get("details") or []))


def _same_move_name(mine, other):
    if _generated_text(mine) and _generated_text(other):
        return True
    return _same_move_name_plain_base(mine, other)


# --- floor tag variants carry plain-English text ---
_merge_dungeon_tag_text_base = merge_dungeon


def _add_tag_texts(merged):
    from glossary import _compose_text
    for fl in (merged or {}).get("floors", []):
        for tag in fl.get("tags", []):
            if tag.get("name") in _FLOOR_ORB_TYPE_TAGS or tag.get("name") == "Preemptive":
                continue
            for variant in tag.get("variants", []):
                variant["text"] = _compose_text([tag["name"]], list(variant.get("details") or []))


def merge_dungeon(*args, **kwargs):
    result = _merge_dungeon_tag_text_base(*args, **kwargs)
    _add_tag_texts(result[0] if isinstance(result, tuple) else result)
    return result

# --- enemy matching: card, then name, then position ---
_match_enemies_base = _match_enemies


def _norm_enemy_name(name):
    return re.sub(r"[【】\s・の]|\(.*?\)|（.*?）|_アイコン$", "", name or "")


def _match_enemies(primary, source):
    matches, used = {}, set()
    for index, enemy in enumerate(primary):
        card = enemy.get("card")
        if card is None:
            continue
        for other, candidate in enumerate(source):
            if other not in used and candidate.get("card") == card:
                matches[index] = candidate; used.add(other); break
    for index, enemy in enumerate(primary):
        if index in matches:
            continue
        name = _norm_enemy_name(enemy.get("name_jp"))
        if not name:
            continue
        for other, candidate in enumerate(source):
            if other in used:
                continue
            if enemy.get("card") is not None and candidate.get("card") is not None:
                continue
            if _norm_enemy_name(candidate.get("name_jp")) == name:
                matches[index] = candidate; used.add(other); break
    if len(primary) == len(source):
        for index, enemy in enumerate(primary):
            if index in matches or index in used:
                continue
            candidate = source[index]
            if enemy.get("card") is not None and candidate.get("card") is not None:
                continue
            # Skip only when the name proves this candidate belongs to another enemy.
            b = _norm_enemy_name(candidate.get("name_jp"))
            if b and any(j != index and _norm_enemy_name(o.get("name_jp")) == b for j, o in enumerate(primary)):
                continue
            matches[index] = candidate; used.add(index)
    unmatched_primary = [e for i, e in enumerate(primary) if i not in matches]
    unmatched_source = [e for i, e in enumerate(source) if i not in used]
    return matches, unmatched_primary, unmatched_source

# --- pair full names (title・name) with short names before falling back to position ---
_match_enemies_fullname_base = _match_enemies


def _short_enemy_name(name):
    name = re.sub(r"[(（][^)）]*[)）]", "", name or "")
    name = name.split("・")[-1]
    return _norm_enemy_name(name) or ""


def _match_enemies(primary, other):
    p_names = [_short_enemy_name(e.get("name_jp")) for e in primary]
    hits = {}
    for j, cand in enumerate(other):
        c = _short_enemy_name(cand.get("name_jp"))
        if not c:
            continue
        found = [i for i, p in enumerate(p_names) if p and (p == c or p.endswith(c) or c.endswith(p))]
        if len(found) == 1:
            hits[j] = found[0]
    # one-to-one only: drop a primary enemy claimed by two source enemies
    claimed = [i for i in hits.values()]
    pairs = {j: i for j, i in hits.items() if claimed.count(i) == 1}
    if not pairs:
        return _match_enemies_fullname_base(primary, other)
    rest_p = [i for i in range(len(primary)) if i not in pairs.values()]
    rest_o = [j for j in range(len(other)) if j not in pairs]
    m, left_p, left_o = _match_enemies_fullname_base(
        [primary[i] for i in rest_p], [other[j] for j in rest_o]
    )
    matches = {i: other[j] for j, i in pairs.items()}
    matches.update({rest_p[k]: c for k, c in m.items()})
    return matches, left_p, left_o

# --- normal moves from another source when the primary lists none ---
_with_extra_actions_normals_base = _with_extra_actions
_ROTATION_KINDS = {"normal", "random", "sequence", "turn", "nth_action", "every_n_turns", "every_turn"}


_REPEATING_KINDS = {"normal", "random", "sequence"}


def _with_one_off_normals(pairs, ordered_candidates):
    # the primary lists only one-off timings; the first source with normals supplies them
    texts = {a.get("text") for a, _ in pairs}
    hits = {a.get("hit") for a, _ in pairs if a.get("hit") is not None}
    for source, candidate in ordered_candidates:
        groups = {}
        for a in candidate.get("actions", []):
            if a.get("timing_kind") == "normal" and a.get("text"):
                groups.setdefault(a.get("when"), []).append(a)
        if not groups:
            continue
        for group in groups.values():
            if all(a.get("text") in texts and (a.get("hit") is None or a.get("hit") in hits) for a in group):
                continue
            pairs.extend((a, source) for a in group)
        break
    return pairs


def _with_extra_actions(enemy, primary, ordered_candidates):
    pairs = _with_extra_actions_normals_base(enemy, primary, ordered_candidates)
    if any(a.get("timing_kind") in _ROTATION_KINDS for a, _ in pairs):
        # one-off timings (first action, Action N, Turn N) still leave the repeating normals unlisted
        if any(a.get("timing_kind") in _REPEATING_KINDS for a, _ in pairs):
            return pairs
        return _with_one_off_normals(pairs, ordered_candidates)
    seen = {(a.get("when"), a.get("text"), a.get("hit")) for a, _ in pairs}
    for source, candidate in ordered_candidates:
        normals = [a for a in candidate.get("actions", [])
                   if a.get("timing_kind") == "normal" and a.get("text")]
        if not normals:
            continue
        for a in normals:
            mark = (a.get("when"), a.get("text"), a.get("hit"))
            if mark not in seen:
                seen.add(mark)
                pairs.append((a, source))
        break
    return pairs

# --- turn-by-turn moves from another source when the primary lists no rotation ---
_with_extra_actions_rotation_base = _with_extra_actions
_ANY_ROTATION = _ROTATION_KINDS | {"first_action"}


def _with_extra_actions(enemy, primary, ordered_candidates):
    pairs = _with_extra_actions_rotation_base(enemy, primary, ordered_candidates)
    if any(a.get("timing_kind") in _ANY_ROTATION for a, _ in pairs):
        return pairs
    have = {a.get("text") for a, _ in pairs if a.get("text")}
    for source, candidate in ordered_candidates:
        groups = {}
        for a in candidate.get("actions", []):
            if a.get("timing_kind") in _ANY_ROTATION and a.get("text"):
                groups.setdefault(a.get("when"), []).append(a)
        if not groups:
            continue
        for group in groups.values():
            # a turn whose every line the primary already lists (e.g. its HP<=50% move) is skipped
            if all(a.get("text") in have for a in group):
                continue
            pairs.extend((a, source) for a in group)
        break
    return pairs

# --- moves when no shields remain are conditional ---
CONDITIONAL_KINDS = set(CONDITIONAL_KINDS) | {"shield_break"}


# --- floor tag variants sort safely when a timing has no number (None) ---
def _variant_sort_key(item):
    (when_key, variant_details), _ = item
    parts = when_key if isinstance(when_key, tuple) else (when_key,)
    return (tuple("" if p is None else str(p) for p in parts),
            tuple("" if d is None else str(d) for d in (variant_details or ())))


# --- a countdown hit another source lists joins the primary's moves ---
_with_extra_actions_countdown_base = _with_extra_actions


def _is_countdown(action):
    return "Countdown lethal" in (action.get("tags") or [])


def _with_extra_actions(enemy, primary, ordered_candidates):
    pairs = _with_extra_actions_countdown_base(enemy, primary, ordered_candidates)
    if any(_is_countdown(a) for a, _ in pairs):
        return pairs
    for source, candidate in ordered_candidates:
        found = [a for a in candidate.get("actions", []) if _is_countdown(a)]
        if not found:
            continue
        a = found[0]
        same = [i for i, (b, _) in enumerate(pairs) if b.get("when") == a.get("when")]
        at = same[-1] + 1 if same else len(pairs)
        return pairs[:at] + [(a, source)] + pairs[at:]
    return pairs
