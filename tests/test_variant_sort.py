import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from merge import _variant_sort_key


def test_none_and_text_timings_sort():
    items = [((("action", "1"), ("for 999 turns",)), {"gamewith"}),
             ((("action", None), ()), {"altema"})]
    assert [k for k, _ in sorted(items, key=_variant_sort_key)][0][0] == ("action", None)
