import re
from pathlib import Path

APP = (Path(__file__).resolve().parents[1] / "site" / "app.js").read_text(encoding="utf-8")


def _block():
    block = APP[APP.index("teamPanel.append(\n  averageDamageField"):]
    return block[: block.index(");")]


def test_multi_hit_directly_above_cleric_split():
    block = _block()
    assert block.index("teamDamageField") < block.index("multiHitField")
    assert "multiHitField,\n  splitClericField," in block


def test_max_hp_halved_is_a_team_debuff_only():
    team = APP[APP.index('title: "Team debuffs"'):]
    team = re.search(r"mechanics: \[([^\]]*)\]", team).group(1)
    assert '"Max HP halved"' in team
    groups = re.findall(r"mechanics: \[([^\]]*)\]", APP[: APP.index("const SKILL_PLANS")])
    assert sum('"Max HP halved"' in g for g in groups) == 1
