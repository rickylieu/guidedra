from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def test_name_sits_under_each_card_box():
    assert "leaderInput.after(leaderName);" in APP
    assert "helperInput.after(helperName);" in APP
    assert 'const leaderName = element("div", "card-name");' in APP


def test_names_update_on_input_and_after_load():
    assert 'input.addEventListener("input", updateCardNames)' in APP
    assert "cardNames = names || {};\n    updateCardNames();" in APP
    body = APP[APP.index("function cardNameText("):]
    body = body[: body.index("\nfunction updateCardNames")]
    assert 'if (!value) return "";' in body
    assert '"Unknown card"' in body


def test_name_style():
    assert ".team-field.card-field {" in CSS
    assert ".card-name {" in CSS
    assert "grid-column: 2;" in CSS
