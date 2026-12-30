"""Generate private reports through the existing local pilot. No scheduling or delivery."""

import argparse
import base64
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import getpass
import os
from sovereign_publications import REGISTRY, EDITIONS, LOOKS, PORTFOLIOS


def generate(call, config, folder):
    proof = call(dict(action="validate", config=config))
    saved = call(dict(action="generate", config=config, expected=proof["publication"]))
    original = call(dict(action="download", id=saved["id"]))
    pdf = base64.b64decode(original["pdf"], validate=True)
    checksum = hashlib.sha256(pdf).hexdigest()
    if checksum != saved["sha256"] or checksum != proof["sha256"]:
        raise ValueError("Publication changed between validation and export")
    name = "_".join(
        [
            "REGIME",
            config["kind"],
            saved["weekly"],
            config["portfolio"],
            config["edition"],
            config["appearance"].replace(" ", "-"),
            saved["publication"][:16],
        ]
    )
    file = folder / (name + ".pdf")
    if file.exists():
        if file.is_symlink() or file.read_bytes() != pdf:
            raise ValueError("Output collision")
    else:
        with file.open("xb") as f:
            f.write(pdf)
    return file, saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", nargs="+", choices=REGISTRY)
    parser.add_argument("--edition", choices=EDITIONS, default="Professional")
    parser.add_argument("--appearance", choices=LOOKS, default=LOOKS[0])
    parser.add_argument("--portfolio", choices=PORTFOLIOS, default="aggregate")
    parser.add_argument("--out", type=Path, default=Path("var/private-publications"))
    args = parser.parse_args()
    os.umask(0o077)
    args.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    headers = {
        "Origin": "http://localhost:8501",
        "Host": "localhost:8501",
        "Content-Type": "application/json",
    }

    def send(path, body=None):
        client = HTTPConnection("127.0.0.1", 8501, timeout=90)
        try:
            client.request(
                "GET" if body is None else "POST",
                path,
                None if body is None else json.dumps(body),
                headers,
            )
            res = client.getresponse()
            if res.status != 200:
                raise RuntimeError(f"Pilot rejected {path} (HTTP {res.status})")
            if path == "/api/login":
                headers["Cookie"] = res.getheader("Set-Cookie").split(";", 1)[0]
            return json.loads(res.read())
        finally:
            client.close()

    send(
        "/api/login",
        dict(username=input("Local editor account > "), password=getpass.getpass()),
    )
    session = send("/api/session")
    headers["X-CSRF-Token"] = session["csrf"]
    try:
        if session["role"] != "tester" or session["must_change"]:
            raise PermissionError("Active editor required")
        for k in args.kind:
            file, m = generate(
                lambda body: send("/api/publications", body),
                dict(
                    kind=k,
                    edition=args.edition,
                    appearance=args.appearance,
                    portfolio=args.portfolio,
                ),
                args.out,
            )
            print(file, m["sha256"], *m["warnings"], sep="\n")
    finally:
        send("/api/logout", {})


if __name__ == "__main__":
    main()
