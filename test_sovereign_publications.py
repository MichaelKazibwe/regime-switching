"""Small deterministic publication boundary fixtures, never served to the pilot."""

from copy import deepcopy
import base64
import hashlib
from xml.etree import ElementTree
import pytest
from research_notice import RESEARCH_NOTICE
from publication_service import catalogue, request, directory
from sovereign_publications import (
    configure,
    render,
    prepare,
    validate_history,
    REGISTRY,
    EDITIONS,
    LOOKS,
)

ACTOR = dict(role="tester", user_id="one")


@pytest.mark.parametrize("kind", REGISTRY)
def test_publication_pages(kind, data):
    i = list(REGISTRY).index(kind) % 3
    spec = configure(
        dict(kind=kind, edition=EDITIONS[i], appearance=LOOKS[(i + 1) % 3])
    )
    previews = []
    pdf = render(spec, data, previews)
    assert pdf.startswith(b"%PDF") and b"/Outlines" in pdf and b"/Link" in pdf
    assert len(previews) == len(prepare(data, spec)["pages"]) + 3
    assert RESEARCH_NOTICE.encode() in base64.b64decode(previews[0])
    for image in previews:
        ElementTree.fromstring(base64.b64decode(image))


def test_publication_checks(data):
    spec = configure({})
    result = prepare(data, spec)
    assert (
        result["summary"]["net"] - result["summary"]["cash"]
    ) * 10000 == pytest.approx(-15)
    assert any("Stale" in w for w in result["warnings"])
    for invalid in [
        dict(sections=[]),
        dict(kind="fake"),
        dict(title="<script>"),
        dict(data={}),
        dict(title="../test"),
        dict(edition="live"),
    ]:
        with pytest.raises(ValueError):
            configure(invalid)
    validate_history(data["training"])
    for action in ["missing", "duplicate", "cost", "history", "probability"]:
        copy = deepcopy(data)
        p = copy["weekly"]["candidates"]["aggregate"]
        if action == "missing":
            p["allocations"] = []
        if action == "duplicate":
            p["allocations"] *= 2
        if action == "cost":
            p["mandate_benchmarks"]["rows"][0]["result"]["trading_costs"] = 0
        if action == "history":
            copy["training"]["strategies"][0]["history"][1][1] = 0.9
        if action == "probability":
            p["projections"]["4"]["loss_frequency"] = 1.1
        with pytest.raises(ValueError):
            validate_history(copy["training"])
            prepare(copy, spec)


def test_publication_archive(tmp_path, data):
    def send(action, actor=ACTOR, **kwargs):
        return request(tmp_path, actor, dict(action=action, **kwargs), lambda: data)

    m, status = send("preview", config={})
    assert status == 200 and not catalogue(tmp_path, ACTOR)["archive"]
    assert send("generate", config={}, expected="old")[1] == 409
    args = dict(config={}, expected=m["publication"])
    with pytest.raises(PermissionError):
        send("generate", dict(ACTOR, role="viewer"), **args)
    saved, _ = send("generate", **args)
    assert saved["id"] == send("generate", **args)[0]["id"]
    assert len(catalogue(tmp_path, ACTOR)["archive"]) == 1
    assert send("template", config={})[0]["type"] == "template"
    key = saved["id"]
    for action in ("download", "regenerate"):
        original, _ = send(action, id=key)
        assert original["pdf"] == m["pdf"]
        assert (
            hashlib.sha256(base64.b64decode(original["pdf"])).hexdigest()
            == saved["sha256"]
        )
    other = dict(ACTOR, user_id="two")
    assert not catalogue(tmp_path, other)["archive"]
    with pytest.raises(OSError):
        send("download", other, id=key)
    with pytest.raises(ValueError):
        send("download", id="../test")
    folder = directory(tmp_path, ACTOR["user_id"]) / key
    (folder / "edition.pdf").write_bytes(b"changed")
    with pytest.raises(ValueError):
        send("download", id=key)
    (folder / "snapshot.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        send("regenerate", id=key)


def test_publication_busy_and_unavailable(data, tmp_path):
    from publication_service import JOB

    with JOB:
        assert (
            request(tmp_path, ACTOR, dict(action="preview", config={}), lambda: data)[1]
            == 429
        )
    data["forecast"] = None
    with pytest.raises(ValueError):
        prepare(data, configure(dict(kind="daily")))
    data["review"] = None
    with pytest.raises(ValueError):
        prepare(data, configure(dict(kind="recalibration")))
    data["weekly"]["candidates"]["aggregate"]["mandate_benchmarks"]["rows"] = []
    with pytest.raises(ValueError):
        prepare(data, configure({}))


def test_long_publication_and_signed_risk(data):
    p = data["weekly"]["candidates"]["aggregate"]
    p["estimated_volatility"] = 0.1
    p["allocations"] = [
        dict(
            symbol=f"T{i}",
            weight=0.01,
            risk_share=-0.01 if i == 0 else 0.03 if i == 1 else 0.01,
            justification="Research position",
        )
        for i in range(100)
    ]
    spec = configure(
        dict(
            kind="portfolio",
            title="A global perspective on institutional risk, diversification and long-term investment objectives",
        )
    )
    prep = prepare(data, spec)
    assert (
        prep["pages"].count(("capital", 11)) == 1 and ("holdings", 19) in prep["pages"]
    )
    assert render(spec, data).startswith(b"%PDF")
    p["allocations"][0]["risk_share"] = 0.01
    with pytest.raises(ValueError):
        prepare(data, spec)


def test_batch_idempotency(data, tmp_path):
    from publication_batch import generate

    def call(body):
        response, status = request(tmp_path, ACTOR, body, lambda: data)
        assert status == 200
        return response

    config = dict(
        kind="risk",
        portfolio="aggregate",
        edition="Executive",
        appearance="Professional Print",
    )
    file, saved = generate(call, config, tmp_path)
    assert generate(call, config, tmp_path)[0] == file
    assert hashlib.sha256(file.read_bytes()).hexdigest() == saved["sha256"]
    file.write_bytes(b"other work")
    with pytest.raises(ValueError):
        generate(call, config, tmp_path)
    assert file.read_bytes() == b"other work"
