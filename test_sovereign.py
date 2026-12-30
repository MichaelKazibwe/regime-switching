"""Contract checks for the authenticated Sovereign frontend."""

import base64
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from pilot_server import sovereign_shell

ROOT = Path(__file__).parent
REFERENCE = ROOT / "design_reference/sovereign_intelligence_v1/approved-reference"


def test_sovereign_shell_matches_signed_script_and_design():
    html = sovereign_shell().decode()
    (script,) = re.findall(r"<script>(.*?)</script>", html, re.S)
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    assert f"script-src 'sha256-{digest}'" in html
    assert "connect-src 'self'" in html
    assert (REFERENCE / "style.css").read_text() in html
    original = (REFERENCE / "app.js").read_text()
    assert original[: original.index("const prefs=")] in script
    for name in ("stats", "regime", "holdings", "candidates"):
        assert f"const {name}=[[" not in script


def test_sovereign_adapters():
    node = shutil.which("node")
    if not node:
        driver = pytest.importorskip("playwright")
        node = str(Path(driver.__file__).parent / "driver/node")
    source = (ROOT / "pilot/sovereign-data.js").read_text()
    subprocess.run(
        [node, "-"],
        text=True,
        check=True,
        input=source
        + """
const assert=require("node:assert/strict");
assert.equal(validDate('2026-02-29'),false);
const p={estimated_volatility:.1,allocations:[
 {symbol:'A',weight:.2,risk_share:-.1,momentum_26w:.15,bucket:'equity'},
 {symbol:'USD_CASH',weight:.8,risk_share:1.1,bucket:'cash'}]};
assert.deepEqual(allocationRows(p)[0],['A',20,-10,'Equity',15]);
assert.equal(allocationRows(p)[1][4],null);
p.estimated_volatility=0;
assert.equal(allocationRows(p)[0][2],null);
p.allocations[0].weight=.1;
assert.deepEqual(allocationRows(p),[]);
assert.deepEqual(allocationRows({allocations:[null]}),[]);
const f={market_session:'2026-12-29',execution_enabled:false,portfolio_activation_enabled:false,
 regimes:['stagflation','inflationary_growth','disinflationary_growth','deflationary_slowdown'],
 prediction:{probabilities:[.1,.2,.3,.4],baseline:[.25,.25,.25,.25]}};
assert.deepEqual(forecastRows(f)[0].slice(0,3),['Inflationary growth',20,25]);
assert.deepEqual(forecastRows({...f,execution_enabled:true}),[]);
assert.deepEqual(forecastRows({...f,synthetic_fixture:true}),[]);
f.prediction.baseline[0]=-.1;
assert.deepEqual(forecastRows(f),[]);
assert.deepEqual(strategyRows({artifact_integrity_verified:false}),[]);
""",
    )


def test_atlas_coverage_and_units():
    import json
    from math import isfinite

    data = json.loads((ROOT / "pilot/atlas.json").read_text())
    countries = {c["name"]: c for c in data["countries"]}
    assert len(countries) == len(data["countries"]) == 177
    assert countries["Uganda"]["code"] == "UGA"
    assert countries["Uganda"]["annual"][0] == [2025, 6.33181157677313]
    assert countries["United States"]["annual"][1][0] == 2024
    assert countries["Antarctica"]["annual"] == [None, None]
    for country in countries.values():
        for ring in country["rings"]:
            assert ring[0] == ring[-1]
            assert all(-180 <= x <= 180 and -90 <= y <= 90 for x, y in ring)
        for record in country["annual"]:
            if record is not None:
                assert 2022 <= record[0] <= 2025 and isfinite(record[1])
