"""The front door's small file must hold the same startups and sums as core.json, in the order the page relies on."""
import json

import pytest

from wildcatter import config, sky

CORE, SKY = config.SITE_DATA / "core.json", config.SITE_DATA / "sky.json"


def fake():
    cols = ["id", "name", "city", "metro", "lon", "label", "status", "inds", "last", "equity"]
    rows = [["b-co", "B Co", "Austin", 0, -97.7, 0, 0, [1], "2026-05-01", 5e6], ["a-two", "A", "Austin", 0, -97.9, 1, 1, [0], None, 0],
            ["west", "West", "El Paso", 1, -106.4, 0, 0, [0], "2020-01-09", 1.0], ["no", "No", "Austin", 0, -97.8, 2, 0, [0], None, 9],
            ["far", "Far", "Marfa", 2, -104.02, 0, 0, [0], "2021-02-01", 7]]
    return {"meta": {"as_of": "2026-12-28", "vocab": {"statuses": ["active", "acquired"]}}, "industries": [], "companies": {"cols": cols, "rows": rows},
            "metros": [{"key": "austin", "lon": -97.75}, {"key": "el-paso", "lon": -106.43}, {"key": "rest-of-texas", "lon": -100.1}],
            "rounds": {"cols": ["c"], "rows": [[1]]}, "funds": {"cols": ["url", "metro"], "rows": [["https://x/data/77/a", 1], ["https://x/data/78/a", 0]]}}


def test_order_ids_and_funds():
    out = sky.build(fake(), {"insights": [{"records": {"funds": ["77"]}}]})
    s = out["stars"]
    assert s["name"] == ["West", "Far", "A", "B Co"]            # metro west to east, then longitude; unconfirmed left out
    assert s["id"] == [0, 0, "a-two", 0] and s["last"] == [202001, 202102, 0, 202605] and s["round"] == [0, 0, 1, 0]
    assert out["outside"] == {1: -104.02} and out["funds"] == {"77": 1}


@pytest.mark.skipif(not SKY.exists(), reason="site data not built")
def test_built_file_agrees_with_core():
    core, s = json.loads(CORE.read_text()), json.loads(SKY.read_text())
    want = {c["id"]: c for c in sky.table(core["companies"]) if c["label"] < 2}
    st = s["stars"]
    got = {i or sky.slug(n): e for i, n, e in zip(st["id"], st["name"], st["equity"])}
    assert got.keys() == want.keys() and s["as_of"] == core["meta"]["as_of"]
    assert all(abs(got[k] - want[k]["equity"]) < 1 for k in want)
