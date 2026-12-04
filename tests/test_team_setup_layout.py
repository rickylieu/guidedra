from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")


def test_header_only_has_dungeon_selector():
    header = HTML[HTML.index('<header class="site-header">'): HTML.index("</header>")]
    assert 'id="dungeon-select"' in header
    assert "<input" not in header
    assert "team-hp" not in header


def test_team_hp_in_team_setup_section():
    section = HTML[HTML.index('id="team-setup"'):]
    section = section[: section.index("</section>")]
    assert 'id="team-hp"' in section
    assert HTML.index('id="team-setup"') < HTML.index('class="overview"')


def test_damage_and_skill_inputs_in_team_panel():
    block = APP[APP.index('skillPlanSection.append(\n  element("h3", "", "Skill plan"),'):]
    block = block[: block.index(");")]
    for name in ["averageDamageField", "teamDamageField", "multiHitField", "splitClericField", "skillInputsField"]:
        assert name not in block
    assert ("teamPanel.append(\n  averageDamageField,\n  teamDamageField,\n  multiHitField,\n"
            "  splitClericField,\n  skillInputsField,\n);") in APP
