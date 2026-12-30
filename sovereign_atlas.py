"""Build the bundled reference map from local public source files. No trading inputs."""

import hashlib
import json
import math
from pathlib import Path

EARTH = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_110m_admin_0_countries.geojson"
INDICATORS = ("NY.GDP.MKTP.KD.ZG", "FP.CPI.TOTL.ZG")
WDI = "https://api.worldbank.org/v2/country/all/indicator/{}?format=json&date=2022:2025&per_page=2000&source=2"


def compile_atlas(root):
    sources = {}

    def read(name, url):
        raw = (root / (name + ".json")).read_bytes()
        sources[name] = dict(url=url, sha256=hashlib.sha256(raw).hexdigest())
        return json.loads(raw)

    earth = read("earth", EARTH)
    if (
        sources["earth"]["sha256"]
        != "6866c877d39cba9c357620878839b336d569f8c662d3cfab4cb1dbe2d39c977f"
    ):
        raise ValueError("Unreviewed map version")
    values = {}
    for indicator in INDICATORS:
        meta, rows = read(indicator, WDI.format(indicator))
        if meta["pages"] != 1 or len(rows) != meta["total"] or meta["sourceid"] != "2":
            raise ValueError("Incomplete WDI response")
        sources[indicator]["updated"] = meta["lastupdated"]
        seen = set()
        for row in rows:
            code, year, value = row["countryiso3code"], int(row["date"]), row["value"]
            if not code:  # WDI income aggregates have no country key.
                continue
            if (
                row["indicator"]["id"] != indicator
                or not 2022 <= year <= 2025
                or (code, year) in seen
            ):
                raise ValueError("Unexpected WDI record")
            seen.add((code, year))
            if value is None:
                continue
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("Invalid percentage")
            country = values.setdefault(code, {})
            if indicator not in country or country[indicator][0] < year:
                country[indicator] = [year, value]

    countries = []
    for f in earth["features"]:
        props, geometry = f["properties"], f["geometry"]
        code = props["ISO_A3_EH"]
        if props["ADM0_A3"] == "KOS":
            code = "XKX"
        name = props["ADMIN"]
        if name == "United States of America":
            name = "United States"
        polygons = geometry["coordinates"]
        if geometry["type"] == "Polygon":
            polygons = [polygons]
        rings = [
            [[round(x, 3), round(y, 3)] for x, y in ring]
            for poly in polygons
            for ring in poly
        ]
        countries.append(
            dict(
                name=name,
                code=code,
                region=props["CONTINENT"],
                rings=rings,
                annual=[values.get(code, {}).get(k) for k in INDICATORS],
            )
        )
    return dict(sources=sources, countries=sorted(countries, key=lambda c: c["name"]))


if __name__ == "__main__":
    data = compile_atlas(Path("var/adoption"))
    Path("pilot/atlas.json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"
    )
    print(
        len(data["countries"]),
        [sum(c["annual"][i] is not None for c in data["countries"]) for i in range(2)],
    )
