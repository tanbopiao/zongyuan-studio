import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from zongyuan_studio.core import serve


def test_only_real_assets_shown():
    r = serve([{"name": "a", "url": "x"}, {"name": "b"}])
    assert len(r["exhibits"]) == 1 and r["hidden"] == 1
