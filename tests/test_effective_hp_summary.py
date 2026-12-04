from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _show():
    block = APP[APP.index("function showEffectiveHp("):]
    return block[: block.index("\nfunction ")]


def test_working_moves_to_tooltip():
    show = _show()
    assert 'element("div", "effective-hp-working")' in show
    assert 'lines.map((line) => element("div", "effective-hp-step", line))' in show
    assert "effectiveHpNote.title" not in show
    assert 'lines.map((line) => element("div", "effective-hp-line", line))' not in show
    assert 'summary.map((line) => element("div", "effective-hp-line", line))' in show


def test_note_shows_only_results():
    show = _show()
    assert '"Effective HP"' in show
    assert "Big hits, with ${largerWhat" in show
    assert "range.lowPct" in show
    assert "explainEffectiveHp(hp, list)" in show


def test_tooltip_hint_style():
    assert ".effective-hp.has-working {" in CSS
    assert "cursor: help;" not in CSS
    assert ".effective-hp.has-working:hover .effective-hp-working" in CSS
    assert ".effective-hp.has-working:focus .effective-hp-working" in CSS
