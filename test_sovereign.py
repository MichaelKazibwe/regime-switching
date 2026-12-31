"""Contract checks for the authenticated Sovereign frontend."""

import base64
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from pilot_server import sovereign_shell
from research_notice import RESEARCH_NOTICE

ROOT = Path(__file__).parent
REFERENCE = ROOT / "design_reference/sovereign_intelligence_v1/approved-reference"


def test_sovereign_shell_matches_signed_script_and_design():
    html = sovereign_shell().decode()
    assert RESEARCH_NOTICE in html
    (script,) = re.findall(r"<script>(.*?)</script>", html, re.S)
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    assert f"script-src 'sha256-{digest}'" in html
    assert "connect-src 'self'" in html
    assert (REFERENCE / "style.css").read_text() in html
    original = (REFERENCE / "app.js").read_text()
    assert original[: original.index("const prefs=")] in script
    for name in ("stats", "regime", "holdings", "candidates"):
        assert f"const {name}=[[" not in script


def test_sovereign_shell_script_parses():
    """Every bundled frontend module must parse; one stray token blanks the UI."""
    node = shutil.which("node")
    if not node:
        driver = pytest.importorskip("playwright")
        node = str(Path(driver.__file__).parent / "driver/node")
    html = sovereign_shell().decode()
    script = "\n".join(re.findall(r"<script>(.*?)</script>", html, re.S))
    assert "publicationStudio" in script
    subprocess.run(
        [node, "--check", "-"], text=True, check=True, input=script, timeout=60
    )


def test_sovereign_live_ui_revision_and_refresh_contract():
    """The preview stamps its own document revision; production pages never poll."""
    html = sovereign_shell().decode()
    assert not re.search(r'<meta name="pilot-ui-revision"', html)
    live = sovereign_shell(live_ui=True).decode()
    stamp = re.search(r'<meta name="pilot-ui-revision" content="[a-f0-9]{64}">', live)[0]
    assert live.replace(stamp, "") == html
    assert hashlib.sha256(sovereign_shell()).hexdigest() == stamp.split('content="')[1][:64]
    script = "\n".join(re.findall(r"<script>(.*?)</script>", html, re.S))
    # Every visible research view polls its source once a minute; a refresh that
    # returns nothing retains the verified snapshot and labels the page.
    assert "setInterval(()=>{if(!document.hidden&&ready" in script
    assert "NOT REFRESHED" in script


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


def test_background_refresh_respects_edits_and_renders_once():
    node = shutil.which("node")
    if not node:
        driver = pytest.importorskip("playwright")
        node = str(Path(driver.__file__).parent / "driver/node")
    source = (ROOT / "pilot/sovereign.js").read_text()
    refresh = source[source.index("function refreshBlocked"):source.index("function historicalStates")]
    harness = """
const assert=require('node:assert/strict');
let ready=true,pending=false,lastInput=0,focused=false,requests=0,renders=0;
const document={hidden:false,activeElement:{matches:()=>focused}};
const dialog={open:false},header={},$=id=>id==='#dialog'?dialog:header;
const sources=async()=>{requests++;return {monitor:{},session:'2026-01-01'}};
let readResearch=async()=>null;
const matched=()=>null,allocationRows=()=>[],strategyRows=()=>[],clean=x=>x;
const render=()=>renders++,toast=msg=>{throw Error(msg)};
let page='portfolio';
(async()=>{
 dialog.open=true;
 await refreshResearch(true);
 dialog.open=false;
 focused=true;
 await refreshResearch(true);
 assert.equal(requests,0);
 focused=false;
 readResearch=async()=>{focused=true;return null};
 await refreshResearch(true);
 assert.equal(requests,1);
 assert.equal(renders,0);
 assert.equal(pending,false);
 focused=false;
 readResearch=async()=>null;
 await refreshResearch(true);
 assert.equal(renders,1);
})().catch(err=>{console.error(err);process.exitCode=1});
"""
    subprocess.run([node, "-"], input=refresh + harness, text=True, check=True, timeout=30)


def test_login_field_contrast():
    """Check both sides of the border and the offset focus ring."""
    login = (ROOT / "pilot/login.html").read_text()
    assert "input{border-color:var(--line-strong)" in login

    def luminance(color):
        channels = (value / 255 for value in bytes.fromhex(color))
        linear = [
            c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
            for c in channels
        ]
        return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722))) + 0.05

    for selector in (":root", "body.day"):
        block = login.split(selector + "{", 1)[1].split("}", 1)[0]
        colors = dict(re.findall(r"--([a-z-]+):#([0-9a-f]{6})", block))
        for token, adjacent, minimum in (
            ("line-strong", "surface", 3),
            ("line-strong", "bg", 3),
            ("accent", "surface", 3),
            ("gold", "surface", 4.5),
        ):
            a, b = luminance(colors[token]), luminance(colors[adjacent])
            assert max(a, b) / min(a, b) >= minimum, (selector, token, adjacent)
