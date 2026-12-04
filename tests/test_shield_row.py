from pathlib import Path

APP = (Path(__file__).resolve().parents[1] / "site" / "app.js").read_text(encoding="utf-8")


def test_shields_share_their_own_line():
    block = APP[APP.index("teamFields.append("):]
    block = block[: block.index(");")]
    assert ('  element("div", "team-break", ""),\n'
            '  teamField(loopingLabel, loopingInput),\n'
            '  teamField(largerLabel, largerInput),\n'
            '  element("div", "team-break", ""),') in block
