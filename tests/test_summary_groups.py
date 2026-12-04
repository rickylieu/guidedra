import re
from pathlib import Path

from glossary import CRITICAL_TAGS, _TAG_PATTERNS

ROOT = Path(__file__).resolve().parents[1]


def summary_groups():
    app = (ROOT / "site/app.js").read_text(encoding="utf-8")
    block = re.search(r"const SUMMARY_GROUPS = \[(.*?)\n\];", app, re.S).group(1)
    return {
        title: re.findall(r'"([^"]+)"', mechanics)
        for title, mechanics in re.findall(r'title: "([^"]+)",\s*mechanics: \[([^\]]*)\]', block)
    }


def test_summary_groups():
    assert summary_groups() == {
        "Damage Absorbs and Voids": ["Damage void", "Damage absorb", "Attribute absorb"],
        "Cleric needs": ["Bind", "Awoken bind", "Unmatchable"],
        "Enemy buffs": ["Enrage", "Sliver-HP enrage", "Enemy shield", "Combo void"],
        "Team debuffs": ["Damage cap set", "Skill delay", "Void buffs", "Skill bind", "Move-time change", "Full-board change", "Your RCV down", "Void assists", "Max HP halved"],
        "Board effects": ["Roulette", "Super blind"],
    }


def test_grouped_mechanics_are_real_tags():
    known = set(CRITICAL_TAGS) | {name for name, _ in _TAG_PATTERNS}
    for title, mechanics in summary_groups().items():
        for name in mechanics:
            assert name in known, f"{title}: unknown tag {name}"
