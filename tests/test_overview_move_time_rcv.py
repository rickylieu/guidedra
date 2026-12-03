import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_summary_lists_move_time_and_rcv_down():
    data = json.loads((ROOT / "site/data/tenkyu-challenge.json").read_text(encoding="utf-8"))
    assert "Floor 3" in data["summary"]["Move-time change"]
    assert "Floor 10" in data["summary"]["Your RCV down"]


def test_site_names_details_and_rcv_void_style():
    app = (ROOT / "site/app.js").read_text(encoding="utf-8")
    css = (ROOT / "site/style.css").read_text(encoding="utf-8")
    assert '"Move-time change": "Move time"' in app
    assert '"Your RCV down": "Reduce RCV"' in app
    assert 'DAMAGE_CAP_TAG, "Move-time change", "Your RCV down"]' in app
    assert 'classes.push("rcv-void")' in app
    assert '.summary-mechanic[data-mechanic="RCV void"]' in css
