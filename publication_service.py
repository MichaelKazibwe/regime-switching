"""Private, bounded, content-addressed publication archive."""

import base64
import logging
import uuid
import hashlib
import json
import re
import threading
import os
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from sovereign_publications import (
    configure,
    render,
    prepare,
    canonical,
    digest,
    require,
    REGISTRY,
    TITLES,
    LOOKS,
    EDITIONS,
    PORTFOLIOS,
    VERSION,
)

JOB = threading.Lock()


def directory(state, actor):
    parent = state / "publications"
    user = parent / digest(actor)
    require(not parent.is_symlink() and not user.is_symlink(), "Invalid archive")
    return user


def read(folder, name):
    f = folder / name
    require(
        not folder.is_symlink() and not f.is_symlink() and f.stat().st_size <= 16000000,
        "Invalid archive",
    )
    return f.read_bytes()


def info(folder):
    m = json.loads(read(folder, "index.json"))
    require(
        m["id"] == folder.name and digest(m["record"]) == m["id"], "Archive integrity"
    )
    return m["record"] | {"id": m["id"]}


def catalogue(state, session):
    user = directory(state, session["user_id"])
    items = []
    errors = 0
    for folder in user.glob("*"):
        if not re.fullmatch("[a-f0-9]{64}", folder.name):
            continue
        try:
            items.append(info(folder))
        except (ValueError, TypeError, KeyError, OSError):
            errors += 1
    return dict(
        registry=REGISTRY,
        names=TITLES,
        looks=LOOKS,
        editions=EDITIONS,
        portfolios=PORTFOLIOS,
        write=session["role"] == "tester",
        archive=sorted(items, key=lambda m: m["created"], reverse=True),
        errors=errors,
        version=VERSION,
    )


def request(state, session, body, source):
    job = uuid.uuid4().hex
    status = 500
    result = {}
    try:
        result, status = _request(state, session, body, source)
        return result, status
    except PermissionError:
        status = 403
        raise
    except (ValueError, KeyError, TypeError, IndexError, OSError, ArithmeticError):
        status = 422
        raise
    finally:
        action = body.get("action")
        logging.getLogger(__name__).info(
            "publication job=%s actor=%s action=%s status=%s edition=%s",
            job,
            digest(session["user_id"]),
            action
            if action
            in ("preview", "validate", "generate", "template", "download", "regenerate")
            else "invalid",
            status,
            result.get("publication", "unissued"),
        )


def _request(state, session, body, source):
    action = body["action"]
    require(
        action
        in ("preview", "validate", "generate", "template", "download", "regenerate"),
        "Invalid action",
    )
    if action in ("generate", "template") and session["role"] != "tester":
        raise PermissionError
    if not JOB.acquire(False):
        return {"error": "Publication engine in use. Please retry."}, 429
    try:
        user = directory(state, session["user_id"])
        if action in ("download", "regenerate"):
            require(
                set(body) == {"action", "id"}
                and re.fullmatch("[0-9a-f]{64}", body["id"]),
                "Unknown version",
            )
            folder = user / body["id"]
            m = info(folder)
            require(m["type"] == "pdf", "Choose a PDF")
            if m.get("restricted"):
                from publication_evidence import bind_account

                current = source()
                bind_account(
                    current,
                    configure(m["config"]),
                    session["user_id"],
                    datetime.now(timezone.utc),
                )
                require(
                    digest(current.get("private_review")) == m["restricted"],
                    "Current review required",
                )
            pdf = read(folder, "edition.pdf")
            if action == "regenerate":
                data = json.loads(read(folder, "snapshot.json"))
                require(
                    digest(data) == m["snapshot"] and m["version"] == VERSION,
                    "Version mismatch",
                )
                pdf = render(configure(m["config"]), data)
            require(hashlib.sha256(pdf).hexdigest() == m["sha256"], "Digest mismatch")
            return dict(m, pdf=base64.b64encode(pdf).decode()), 200
        require(
            set(body)
            == (
                {"action", "config", "expected"}
                if action == "generate"
                else {"action", "config"}
            ),
            "Invalid fields",
        )
        spec = configure(body["config"])
        data = source()
        from publication_evidence import bind_account

        bind_account(data, spec, session["user_id"], datetime.now(timezone.utc))
        prep = prepare(data, spec)
        if action == "generate" and prep["id"] != body["expected"]:
            return {"error": "Evidence or settings changed. Preview again."}, 409
        previews = [] if action == "preview" else None
        pdf = render(spec, data, previews)
        require(
            pdf.startswith(b"%PDF")
            and pdf.rstrip().endswith(b"%%EOF")
            and len(pdf) < 16000000,
            "Output limit",
        )
        record = dict(
            restricted=digest(data["private_review"])
            if "private_review" in data
            else None,
            actor=digest(session["user_id"]),
            validation="RECONCILED_RESEARCH_ONLY",
            approval="NOT_GRANTED",
            sources=dict(
                weekly=data["weekly"]["research_id"],
                training=data["training"]["run_id"],
                forecast=(data["forecast"] or {}).get("forecast_id"),
            ),
            config=asdict(spec),
            version=VERSION,
            weekly=data["weekly"]["market_session"],
            daily=data["training"]["market_session"],
            warnings=prep["warnings"],
            summary=prep["summary"],
            pages=prep["pages"],
            snapshot=prep["snapshot"],
            publication=prep["id"],
            sha256=hashlib.sha256(pdf).hexdigest(),
            type="template" if action == "template" else "pdf",
            model=(data["review"] or {}).get("decision", "Unavailable"),
        )
        if action in ("generate", "template"):
            user.mkdir(mode=0o700, parents=True, exist_ok=True)
            for item in catalogue(state, session)["archive"]:
                if item["type"] == record["type"] and item["publication"] == prep["id"]:
                    return item, 200
            require(len(list(user.iterdir())) < 100, "Archive full")
            record["created"] = datetime.now(timezone.utc).isoformat()
            key = digest(record)
            with tempfile.TemporaryDirectory(dir=user) as tmp:
                folder = Path(tmp)
                (folder / "index.json").write_bytes(
                    canonical(dict(record=record, id=key))
                )
                if action == "generate":
                    payload = canonical(data)
                    require(len(payload) <= 16000000, "Snapshot limit")
                    (folder / "edition.pdf").write_bytes(pdf)
                    (folder / "snapshot.json").write_bytes(payload)
                os.rename(folder, user / key)
            return dict(record, id=key), 200
        if action == "preview":
            record["images"] = previews
            record["pdf"] = base64.b64encode(pdf).decode()
        return record, 200
    finally:
        JOB.release()
