import json
from pathlib import Path

from glossary import _compose_text

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def test_requested_examples():
    assert _compose_text(["Board change"], ["for 3 turns", "5×4"]) == "5×4 board size change (3 turns)"
    assert _compose_text(["Weakened orbs", "Preemptive"], ["for 4 turns"]) == "Weakened orbs skyfall (4 turns)"
    assert _compose_text(["Status immunity", "Preemptive"], ["for 10 turns"]) == "Status shield (10 turns)"
    assert _compose_text(["Status immunity"], ["for 1 turn"]) == "Status shield (1 turn)"


def test_other_rewordings():
    assert _compose_text(["Board change", "Clouds"], ["for 1 turn", "2×2"]) == "2×2 clouds (1 turn)"
    assert _compose_text(["Damage void"], ["for 10 turns", "5B or more"]) == "Voids damage of 5B or more (10 turns)"
    assert _compose_text(["Combo absorb"], ["for 1 turn", "3 or fewer combos"]) == "Absorbs damage from 3 or fewer combos (1 turn)"
    assert _compose_text(["Bombs", "Orbs spawned"], ["Bomb", "8 orbs"]) == "Spawns 8 Bomb orbs"
    assert _compose_text(["Unmatchable"], ["for 2 turns", "Dark, Heart"]) == "Unmatchable: Dark, Heart (2 turns)"
    assert _compose_text(["Preemptive"], ["for 5 turns"]) == "Preemptive (5 turns)"


def test_no_published_line_uses_old_turn_wording():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    assert "(for " not in a["text"], (p.stem, fl["label"], a["text"])
                    assert "Status immunity" not in a["text"], a["text"]


def test_reduce_atk_and_jammers_tidy():
    assert _compose_text(["Reduce ATK"], ["for 2 turns", "ATK reduced by 80%"]) == "ATK reduced by 80% (2 turns)"
    assert _compose_text(["Reduce ATK"], ["for 1 turn", "ATK reduced by 50%"]) == "ATK reduced by 50% (1 turn)"
    assert _compose_text(["Jammers"], ["for 5 turns", "Jammer"]) == "Jammers (5 turns)"


def test_no_published_line_starts_reduce_atk_colon():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    assert not a["text"].startswith("Reduce ATK:"), (p.stem, fl["label"], a["text"])


def test_vague_reduce_atk_has_no_prefix():
    assert _compose_text(["Reduce ATK"], ["for 1 turn", "ATK greatly reduced (percentage unspecified)"]) == \
        "ATK greatly reduced (percentage unspecified) (1 turn)"


def test_generated_lines_refine_across_wording():
    from merge import _same_move_name
    mine = {"tags": ["Reduce ATK"], "details": ["for 2 turns", "ATK greatly reduced (percentage unspecified)"]}
    mine["text"] = _compose_text(mine["tags"], mine["details"])
    other = {"tags": ["Reduce ATK"], "details": ["for 2 turns", "ATK reduced by 80%"]}
    other["text"] = _compose_text(other["tags"], other["details"])
    assert _same_move_name(mine, other)
    named = dict(other, text="Crushing Blow: ATK reduced by 80% (2 turns)")
    assert not _same_move_name(mine, named)


def test_site_reads_colours_from_details_and_says_status_shield():
    js = (Path(__file__).resolve().parents[1] / "site" / "app.js").read_text(encoding="utf-8")
    assert 'return action.details.join(", ")' in js
    assert '"Status immunity": "Status shield"' in js


def test_reduce_rcv_wording():
    assert _compose_text(["Your RCV down"], ["for 3 turns", "RCV halved"]) == "Reduce RCV by 50% (3 turns)"
    assert _compose_text(["Your RCV down"], ["for 2 turns", "RCV ×0.5"]) == "Reduce RCV by 50% (2 turns)"
    assert _compose_text(["Your RCV down"], ["for 2 turns", "RCV ×0.25"]) == "Reduce RCV by 75% (2 turns)"


def test_no_published_line_says_rcv_halved():
    for p in DATA.glob("*.json"):
        if p.name.endswith("-debug.json") or p.name == "index.json":
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for fl in d.get("floors", []):
            for e in fl["enemies"]:
                for a in e["actions"]:
                    assert not a["text"].startswith(("RCV halved", "RCV ×")), (p.stem, fl["label"], a["text"])
