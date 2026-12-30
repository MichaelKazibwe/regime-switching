"""Sovereign Hybrid v1.0 vector primitives adapted from the approved generator."""

from pathlib import Path
from html import escape
import base64
import json
from io import BytesIO
from threading import RLock
import math
import numpy as np
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from research_notice import RESEARCH_NOTICE
from tagged_pdf import TaggedCanvas

LOCK = RLock()
FONTS = (
    Path(__file__).parent / "design_reference/publications/sovereign_hybrid_v1/fonts"
)
for name, file in [
    ("I", "Inter_400Regular.ttf"),
    ("IB", "Inter_700Bold.ttf"),
    ("S", "PlayfairDisplay_400Regular.ttf"),
    ("SI", "PlayfairDisplay_400Regular_Italic.ttf"),
    ("M", "DejaVuSansMono.ttf"),
]:
    pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))
W, H = A4
M = 52
CW = W - 2 * M
G = 14
P = {
    "mid": "#080F1C",
    "midpanel": "#142238",
    "atlas": "#081B25",
    "atlaspanel": "#12303E",
    "gold": "#C9AA72",
    "goldink": "#92713C",
    "ivory": "#F5F3ED",
    "ivpanel": "#E5E5DC",
    "forest": "#203D35",
    "ink": "#203043",
    "muted": "#526578",
    "faint": "#64768A",
    "line": "#D0D9E3",
    "white": "#FFFFFF",
    "platinum": "#EDF1F5",
    "teal": "#4DC9BD",
    "tealD": "#16796D",
    "blue": "#77A9DB",
    "blueD": "#426B9B",
    "red": "#B13D4C",
    "pink": "#E48288",
    "light": "#E8EDF4",
    "mist": "#AAB8CA",
    "graphite": "#191E25",
    "obsidian": "#0B0D10",
}


def paint(spec, data, pages, identity, previews=None):
    with LOCK:
        output = BytesIO()
        C = TaggedCanvas(
            output, pagesize=A4, pageCompression=1, invariant=1, initialFontName="I"
        )
        C.setTitle(spec.title)
        C.setAuthor("REGIME | Sovereign Publications")
        printing = spec.appearance == "Professional Print"
        screen = spec.appearance == "Immersive Digital"
        P = globals()["P"].copy()
        if printing:
            P.update(
                mid="#FFFFFF",
                atlas="#FFFFFF",
                midpanel="#F1F4F7",
                atlaspanel="#F1F4F7",
                light="#203043",
                mist="#526578",
                gold="#795B29",
                teal="#16796D",
                blue="#426B9B",
                pink="#B13D4C",
                ivory="#FFFFFF",
                platinum="#F5F6F7",
                goldink="#795B29",
            )

        fragments = []

        def svg(tag, **attrs):
            if previews is None:
                return
            text = attrs.pop("text", None)
            style = " ".join(
                k.replace("_", "-") + '="' + escape(str(v)) + '"'
                for k, v in attrs.items()
            )
            fragments.append(f"<{tag} {style}>" + escape(text or "") + f"</{tag}>")

        def colour(c):
            return P.get(c, c) if c else "none"

        def words(x, y, text, font, size, c, width, align="left"):
            svg(
                "text",
                x=x,
                y=y + size * 0.86,
                text=text,
                fill=colour(c),
                font_size=size,
                font_family="serif"
                if font in ("S", "SI")
                else "monospace"
                if font == "M"
                else "sans-serif",
                font_style="italic" if font == "SI" else "normal",
                font_weight="bold" if font == "IB" else "normal",
                text_anchor=dict(left="start", center="middle", right="end")[align],
                textLength=width,
                lengthAdjust="spacingAndGlyphs",
            )

        def finish():
            if previews is not None:
                raw = (
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">'
                    + "".join(fragments)
                    + "</svg>"
                )
                previews.append(base64.b64encode(raw.encode()).decode())
                fragments.clear()
            C.showPage()

        def equation(i, x, y, alt):
            shape = json.loads(
                (Path(__file__).parent / "pilot/publication-math.json").read_text()
            )[i]
            curve = C.beginPath()
            for op, *v in shape:
                args = [(x + a if j % 2 == 0 else H - y - a) for j, a in enumerate(v)]
                {
                    "M": curve.moveTo,
                    "L": curve.lineTo,
                    "C": curve.curveTo,
                    "Z": curve.close,
                }[op](*args)
            with C.element("Figure", marked=True, alt=alt):
                C.setFillColor(col(fg))
                C.drawPath(curve, stroke=0, fill=1)
            svg(
                "path",
                transform=f"translate({x} {y})",
                fill=colour(fg),
                d=" ".join(" ".join(map(str, row)) for row in shape),
            )

        def col(c):
            return HexColor(P.get(c, c))

        def box(x, y, w, h, fill, stroke=None, r=0):
            svg(
                "rect",
                x=x,
                y=y,
                width=w,
                height=h,
                rx=r,
                fill=colour(fill),
                stroke=colour(stroke),
            )
            C.setFillColor(col(fill))
            C.setStrokeColor(col(stroke or fill))
            C.setLineWidth(0.55)
            if r:
                C.roundRect(x, H - y - h, w, h, r, fill=1, stroke=int(bool(stroke)))
            else:
                C.rect(x, H - y - h, w, h, fill=1, stroke=int(bool(stroke)))

        def rule(x, y, x2, y2, c="line", lw=0.6, dash=None):
            C.setStrokeColor(col(c))
            C.setLineWidth(lw)
            C.setDash(dash or [])
            svg("line", x1=x, y1=y, x2=x2, y2=y2, stroke=colour(c), stroke_width=lw)
            C.line(x, H - y, x2, H - y2)
            C.setDash([])

        def tx(x, y, s, fs=10, font="I", color="ink", align="left", maxw=None):
            s = str(s)
            tw = pdfmetrics.stringWidth(s, font, fs)
            if maxw is not None and tw > maxw + 0.2:
                raise ValueError(f"Text too wide {s!r}: {tw:.1f} > {maxw:.1f}")
            words(x, y, s, font, fs, color, tw, align)
            C.setFont(font, fs)
            C.setFillColor(col(color))
            yy = H - y - fs * 0.86
            if align == "right":
                C.drawRightString(x, yy, s)
            elif align == "center":
                C.drawCentredString(x, yy, s)
            else:
                C.drawString(x, yy, s)

        def track(x, y, s, fs=9, color="gold", spacing=1.5, font="IB", align="left"):
            w = pdfmetrics.stringWidth(s, font, fs) + max(0, len(s) - 1) * spacing
            if align == "center":
                x -= w / 2
            if align == "right":
                x -= w
            words(x, y, s, font, fs, color, w)
            t = C.beginText(x, H - y - fs * 0.86)
            t.setFont(font, fs)
            t.setFillColor(col(color))
            t.setCharSpace(spacing)
            t.textOut(s)
            t.setCharSpace(0)
            C.drawText(t)

        def para(x, y, s, w, fs=10.4, leading=15.3, font="I", color="ink", maxh=None):
            lines = []
            for part in s.split("\n"):
                line = ""
                for word in part.split():
                    test = (line + " " + word).strip()
                    if pdfmetrics.stringWidth(test, font, fs) > w and line:
                        lines.append(line)
                        line = word
                    else:
                        line = test
                lines.append(line)
            hh = len(lines) * leading
            if maxh is not None and hh > maxh + 0.1:
                raise ValueError(f"Paragraph overflow {s[:65]}: {hh} > {maxh}")
            for i, line in enumerate(lines):
                tx(x, y + i * leading, line, fs, font, color, maxw=w)
            return y + hh

        def circle(x, y, r, fill=None, stroke=None, lw=0.7):
            C.setLineWidth(lw)
            C.setFillColor(col(fill or "white"))
            C.setStrokeColor(col(stroke or fill or "white"))
            svg(
                "circle",
                cx=x,
                cy=y,
                r=r,
                fill=colour(fill),
                stroke=colour(stroke),
                stroke_width=lw,
            )
            C.circle(x, H - y, r, fill=int(bool(fill)), stroke=int(bool(stroke)))

        def ellipse(x, y, rx, ry, stroke="gold", lw=0.65, angle=0):
            C.saveState()
            svg(
                "ellipse",
                cx=x,
                cy=y,
                rx=rx,
                ry=ry,
                fill="none",
                stroke=colour(stroke),
                stroke_width=lw,
                transform=f"rotate({-angle} {x} {y})",
            )
            C.translate(x, H - y)
            C.rotate(angle)
            C.setStrokeColor(col(stroke))
            C.setLineWidth(lw)
            C.ellipse(-rx, -ry, rx, ry, stroke=1, fill=0)
            C.restoreState()

        def path(points, c="teal", lw=1.3, fill=None, closed=False, dash=None):
            svg(
                "polygon" if closed else "polyline",
                points=" ".join(f"{x:.2f},{y:.2f}" for x, y in points),
                stroke=colour(c),
                stroke_width=lw,
                fill=colour(fill),
            )
            pp = C.beginPath()
            pp.moveTo(points[0][0], H - points[0][1])
            for x, y in points[1:]:
                pp.lineTo(x, H - y)
            if closed:
                pp.close()
            C.setStrokeColor(col(c))
            C.setFillColor(col(fill or c))
            C.setLineWidth(lw)
            C.setDash(dash or [])
            C.drawPath(pp, stroke=int(lw > 0), fill=int(bool(fill)))
            C.setDash([])

        def monogram(x, y, r=17, fg="gold"):
            circle(x, y, r, stroke=fg, lw=0.85)
            circle(x, y, r - 3, stroke=fg, lw=0.33)
            tx(x, y - r * 0.68, "R", r * 1.35, "S", fg, "center")

        def link(x, y, w, h, key):
            C.linkRect("", key, (x, H - y - h, x + w, H - y), relative=0, thickness=0)

        def head(k, title, sub, dark=False):
            track(M, 65, k, 8.4, "teal" if dark else "goldink", 1.45)
            tx(M, 83, title, 31, "S", "light" if dark else "ink", maxw=CW)
            para(M, 126, sub, CW, 10.4, 15, "I", "mist" if dark else "muted", maxh=32)

        def section(x, y, title, sub=None, dark=False):
            tx(x, y, title, 12.4, "IB", "light" if dark else "ink")
            if sub:
                tx(x, y + 20, sub, 8.4, "I", "mist" if dark else "muted")

        def label(x, y, s, dark=False):
            track(x, y, s.upper(), 8, "gold" if dark else "goldink", 0.85)

        def caption(x, y, s, w, dark=False):
            return para(
                x, y, s, w, 8.2, 11.4, "I", "mist" if dark else "muted", maxh=35
            )

        def badge(x, y, s, fill="platinum", fg="blueD"):
            w = pdfmetrics.stringWidth(s, "M", 7.2) + 15
            box(x, y, w, 18, fill, r=3)
            tx(x + 7.5, y + 5, s, 7.2, "M", fg)
            return w

        def globe(cx, cy, r):
            for a in [0.25, 0.5, 0.75, 1]:
                circle(cx, cy, r * a, stroke="#294657", lw=0.55)
            for v in [0.25, 0.5, 0.78, 1]:
                ellipse(cx, cy, r * v, r, "#35566A", 0.7)
            for v in [0.30, 0.60]:
                ellipse(cx, cy, r, r * v, "#35566A", 0.6)
            ellipse(cx, cy, r * 1.29, r * 0.31, "gold", 0.9, 27)
            ring = [
                (cx + r * 1.12 * math.cos(t), cy + r * 1.12 * math.sin(t))
                for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)
            ]
            for x, y in ring:
                circle(x, y, 1.3, fill="gold")
            for angle, rd in [(35, 0.75), (136, 0.9), (242, 0.65), (300, 0.95)]:
                a = math.radians(angle)
                x = cx + rd * r * math.cos(a)
                y = cy + rd * r * math.sin(a)
                circle(x, y, 3, "gold")
            # Abstract, non-data cartographic grid, original motif
            path(
                [
                    (cx - r * 0.83, cy + r * 0.35),
                    (cx - r * 0.46, cy + r * 0.18),
                    (cx - r * 0.15, cy + r * 0.23),
                    (cx + r * 0.19, cy - r * 0.22),
                    (cx + r * 0.45, cy - r * 0.08),
                    (cx + r * 0.8, cy - r * 0.54),
                ],
                "teal",
                2.0,
            )
            for px, py in [
                (cx - r * 0.83, cy + r * 0.35),
                (cx + r * 0.19, cy - r * 0.22),
                (cx + r * 0.8, cy - r * 0.54),
            ]:
                circle(px, py, 3.8, "atlas", "teal", 1.2)

        def linechart(
            x,
            y,
            w,
            h,
            series,
            low=None,
            high=None,
            yticks=5,
            labels=None,
            dark=False,
            fmt=lambda v: f"{v:.0f}",
            band=None,
            zero=False,
        ):
            fg = "mist" if dark else "muted"
            grid = "#2C3C54" if dark else "line"
            left = x + 44
            right = x + w - 12
            top = y + 9
            bot = y + h - 24
            vals = np.concatenate(
                [np.array(v) for n, v, c in series]
                + ([np.array(band[0]), np.array(band[1])] if band else [])
            )
            low = float(np.min(vals)) if low is None else low
            high = float(np.max(vals)) if high is None else high
            ns = len(series[0][1])

            def xx(i):
                return left + (right - left) * i / (ns - 1)

            def yy(v):
                return bot - (v - low) / (high - low) * (bot - top)

            for v in np.linspace(low, high, yticks):
                ly = yy(v)
                rule(left, ly, right, ly, grid, 0.55)
                tx(left - 8, ly - 4, fmt(v), 8, "M", fg, "right")
            if zero and low < 0 < high:
                rule(left, yy(0), right, yy(0), fg, 0.9)
            if band:
                a, b, fc = band
                path(
                    [(xx(i), yy(v)) for i, v in enumerate(a)]
                    + [(xx(i), yy(v)) for i, v in reversed(list(enumerate(b)))],
                    fc,
                    0,
                    fc,
                    True,
                )
            for n, v, c in series:
                path([(xx(i), yy(z)) for i, z in enumerate(v)], c, 1.8)
            if labels is None:
                labels = [(0, "Start"), (ns - 1, "End")]
            for i, t in labels:
                tx(xx(i), bot + 8, t, 8, "M", fg, "center")

        def metric(x, y, w, k, v, sub, dark=False, fill=None):
            box(
                x,
                y,
                w,
                77,
                fill or ("midpanel" if dark else "white"),
                stroke="#2C3C54" if dark else "line",
                r=4,
            )
            tx(
                x + 12,
                y + 11,
                k.upper(),
                7.8,
                "IB",
                "mist" if dark else "muted",
                maxw=w - 24,
            )
            tx(x + 12, y + 26, v, 23, "S", "light" if dark else "ink", maxw=w - 24)
            tx(x + 12, y + 58, sub, 7.4, "I", "mist" if dark else "muted", maxw=w - 24)

        def note(x, y, w, k, s, dark=False):
            box(x, y, w, 74, "atlaspanel" if dark else "platinum", r=3)
            box(x, y, 3, 74, "gold" if dark else "goldink")
            tx(x + 13, y + 11, k, 10.1, "IB", "light" if dark else "ink")
            para(
                x + 13,
                y + 29,
                s,
                w - 26,
                9.3,
                13.3,
                "I",
                "mist" if dark else "muted",
                maxh=41,
            )

        w = data["weekly"]
        t = data["training"]
        p = w["candidates"][spec.portfolio]
        a = p["allocations"]
        r = p["mandate_benchmarks"]["rows"][0]["result"]
        s = identity["summary"]
        ev = t["evaluation"]
        names = identity["names"]
        n = len(pages) + 3
        weekly = w["market_session"]
        daily = t["market_session"]

        def pc(x):
            return "—" if x is None else f"{x:.2%}"

        def start(i, key, title, d):
            nonlocal dark, fg, sub, accent, bad
            dark = d and not printing
            fg, sub, accent, bad = (
                ("light", "mist", "teal", "pink")
                if dark
                else ("ink", "muted", "tealD", "red")
            )
            C.bookmarkPage(key)
            C.addOutlineEntry(title, key)
            with C.artifact():
                box(
                    0,
                    0,
                    W,
                    H,
                    (
                        "atlas"
                        if title in (names["macro"], names["scenario"]) and not screen
                        else "mid"
                    )
                    if dark
                    else "white"
                    if printing
                    or title in (names["math"], names["evidence"], names["terms"])
                    else "platinum"
                    if title in (names["risk"], names["capital"])
                    else "ivory",
                )
                if key in ("cover", "close"):
                    box(0, 0, 8, H, "gold")
                    return
                monogram(64, 32, 11, "gold" if dark else "goldink")
                track(85, 26, "REGIME", 10, fg)
                track(
                    W - M,
                    28,
                    "SOVEREIGN PUBLICATIONS   /   " + spec.edition.upper(),
                    7,
                    sub,
                    1,
                    align="right",
                )
                rule(M, 49, W - M, 49, sub)
                rule(M, 787, W - M, 787, sub)
                tx(
                    M,
                    800,
                    "PRIVATE   /   RESEARCH ONLY     •     "
                    + weekly
                    + "     /     "
                    + spec.portfolio.upper(),
                    8,
                    "M",
                    sub,
                )
                tx(W - M, 800, f"{i:02}   /   {n:02}", 8, "M", fg, "right")
                if i > 2:
                    tx(402, 800, "CONTENTS", 8, "IB", accent)
                    link(400, 795, 60, 18, "contents")

        dark = fg = sub = accent = bad = None

        def cards(items):
            width = (CW - 2 * G) / 3
            for j, (k, v, u) in enumerate(items):
                metric(M + j * (width + G), 177, width, k, v, u, dark)

        def table(headers, rows, y=300, step=34):
            gap = (CW - 180) / (len(headers) - 1)
            for j, row in enumerate([headers, *rows]):
                z = y + j * step
                rule(M, z + step - 6, W - M, z + step - 6, sub if dark else "line", 0.4)
                for h, val in enumerate(row):
                    tx(
                        M if not h else M + 180 + h * gap,
                        z + 3,
                        str(val),
                        8.6,
                        "IB" if not j else "M" if h else "I",
                        accent if not j else fg,
                        "right" if h else "left",
                        175 if not h else gap - 4,
                    )

        def bars(rows, y=300, step=39):
            scale = 112 / max([abs(x) for _, x in rows] + [1e-10])
            for j, (k, v) in enumerate(rows):
                z = y + j * step
                tx(M, z, k, 9, "I", fg, maxw=165)
                rule(345, z - 5, 345, z + 15, sub)
                if v:
                    box(
                        345 + min(0, v * scale),
                        z,
                        abs(v * scale),
                        9,
                        accent if v >= 0 else bad,
                    )
                tx(W - M, z, pc(v), 9, "M", fg, "right", 75)

        def call(y, k, msg):
            note(M, y, CW, k, msg, dark)

        start(1, "cover", spec.title, True)
        with C.artifact():
            monogram(M + 18, 61, 17)
            track(M + 48, 44, "REGIME", 22, "gold", 5, "S")
            track(M + 49, 79, "SOVEREIGN PUBLICATIONS", 8, "mist", 2.1)
            rule(M, 111, W - M, 111, "gold", 0.65)
            globe(W / 2, 519, 124)
            rule(M, 685, W - M, 685, "gold", 0.6)
        with C.element("H1", marked=True):
            track(
                M,
                146,
                spec.portfolio.upper() + "  /  " + spec.kind.upper() + " RESEARCH",
                8.7,
                "teal",
                1.2,
            )
            for size in (42, 38, 34, 30, 26, 22):
                try:
                    end = para(M, 182, spec.title, CW, size, size * 1.24, "S", fg, 135)
                    break
                except ValueError:
                    if size == 22:
                        raise
            para(M, max(312, end + 6), spec.subtitle, CW, 13, 17, "SI", "gold", 36)
        with C.element("P", marked=True):
            tx(
                M,
                706,
                "WEEKLY   " + weekly + "     /     DAILY   " + daily,
                9,
                "IB",
                fg,
            )
            tx(W - M, 706, spec.edition.upper() + " EDITION", 9, "M", sub, "right")
            tx(
                M,
                731,
                spec.appearance + "   /   v" + spec.version,
                11,
                "I",
                fg,
                maxw=CW,
            )
            badge(
                M,
                760,
                "STALE HISTORICAL DATA"
                if data["stale"]
                else "HISTORICAL + HYPOTHETICAL",
                "midpanel",
                "gold",
            )
            tx(W - M, 765, "PRIVATE   /   RESEARCH ONLY", 7.3, "M", sub, "right")
            tx(M, 790, RESEARCH_NOTICE, 9, "I", fg, maxw=CW)
        finish()
        start(2, "contents", "Contents", screen)
        with C.element("H1", marked=True):
            head(
                "ORIENTATION",
                "Inside this edition",
                "Select a chapter to open it. Use the footer to return to this index.",
                dark,
            )
        with C.element("P", marked=True):
            listed = list(dict.fromkeys(k for k, _ in pages))
            for j, (key, idx) in enumerate(dict.fromkeys(pages)):
                if idx:
                    continue
                z = 177 + listed.index(key) * min(38, 515 / len(listed))
                tx(M, z, names[key], 13, "S", fg)
                tx(W - M, z, f"{j + 3:02}", 11, "M", accent, "right")
                rule(
                    M,
                    z + (20 if len(listed) > 17 else 25),
                    W - M,
                    z + (20 if len(listed) > 17 else 25),
                    sub,
                    0.35,
                )
                link(M, z - 4, CW, min(30, 515 / len(listed)), str(j))
            call(
                704,
                "Reading the evidence",
                "USD research simulations. The weekly portfolio, daily strategy test and shadow forecast have distinct dates and assumptions. No allocation change is authorised.",
            )
        finish()
        for j, (k, idx) in enumerate(pages):
            title = names[k] + (f"  /  {idx + 1}" if idx else "")
            start(
                j + 3, str(j), title, screen or k in ("macro", "strategy", "scenario")
            )
            with C.element("H1", marked=True):
                head(
                    f"CHAPTER   /   {j + 1:02}",
                    title,
                    (
                        "Frozen evaluation   /   " + ev["start"] + " to " + ev["end"]
                        if k
                        in (
                            "strategy",
                            "model",
                            "performance",
                            "correlation",
                            "covariance",
                            "rolling",
                            "scatter",
                        )
                        else "Daily shadow evidence   /   " + daily
                        if k == "macro"
                        or (
                            k == "brief"
                            and data["forecast"]
                            and spec.kind in ("monthly", "annual", "daily")
                        )
                        else f"{spec.portfolio.title()}   /   Weekly research through {weekly}"
                    )
                    + "   •   USD",
                    dark,
                )
            with C.element("Sect", marked=True):
                tip = "Read alongside the evidence passport. Historical results cannot establish future performance."
                if (
                    k == "brief"
                    and spec.kind in ("monthly", "annual", "daily")
                    and data["forecast"]
                ):
                    f = data["forecast"]
                    probs = f["prediction"]["probabilities"]
                    lead = int(np.argmax(probs))
                    labels = [x.replace("_", " ").title() for x in f["regimes"]]
                    label(M, 192, "Daily evidence   /   " + daily, dark)
                    bars(list(zip(labels, probs)), 237, 47)
                    call(
                        456,
                        "Largest shadow weight",
                        f"{labels[lead]} has a model weight of {pc(probs[lead])}. Compare against the unconditional baseline in the Regime Compass.",
                    )
                    call(
                        562,
                        "Use in research",
                        "Maintain the incumbent decision. Review forecast maturity, input coverage and the cost of changing allocations before drawing an investment conclusion.",
                    )
                    tip = "Dated model states only. These probabilities are not cumulative calendar-period returns, personal forecasts or an approved trading signal."
                elif k == "brief":
                    gap = s["net"] - s["cash"]
                    cards(
                        [
                            ("Candidate", pc(s["net"]), "Net historical replay"),
                            ("Cash proxy", pc(s["cash"]), "Dated Treasury proxy"),
                            (
                                "Difference",
                                f"{gap * 10000:+.1f} bp",
                                "Candidate less cash",
                            ),
                        ]
                    )
                    section(
                        M,
                        297,
                        f"Matched comparison   /   {s['weeks']} weeks",
                        dark=dark,
                    )
                    bars(
                        [
                            ("Candidate", s["net"]),
                            ("Cash proxy", s["cash"]),
                            ("Active return", gap),
                        ],
                        350,
                        44,
                    )
                    call(
                        505,
                        "Decision context",
                        f"The candidate {'trailed' if gap < 0 else 'matched' if not gap else 'exceeded'} cash. Assess whether the mandate justifies the risk and implementation costs before considering any change.",
                    )
                    call(
                        597,
                        "Risk in context",
                        f"Peak-to-trough loss was {pc(s['drawdown'])} at weekly marks. The longest underwater spell lasted {r['longest_underwater_weeks']} weeks. Daily losses could have been larger.",
                    )
                    tip = (
                        "Historical diagnostic only. The policy was not selected on an independent holdout. "
                        + (
                            "Stale inputs. Refresh before review."
                            if data["stale"]
                            else "Independent validation remains necessary."
                        )
                    )
                elif k == "capital":
                    section(M, 176, "Capital DNA   /   position weights", dark=dark)
                    x = M
                    for h, row in enumerate(a):
                        width = CW * row["weight"]
                        box(
                            x,
                            213,
                            width,
                            22,
                            [
                                accent,
                                "gold" if dark else "goldink",
                                "blue" if dark else "blueD",
                                sub,
                            ][h % 4],
                        )
                        x += width
                    label(
                        M,
                        267,
                        "Signed variance contribution   /   zero at centre",
                        dark,
                    )
                    rows = a[idx * 9 : idx * 9 + 9]
                    if s["volatility"]:
                        bars(
                            [
                                (
                                    v["symbol"] + "   " + pc(v["weight"]) + " capital",
                                    v["risk_share"],
                                )
                                for v in rows
                            ],
                            305,
                        )
                    else:
                        call(316, "Undefined shares", "The estimated variance is zero.")
                    tip = "The strip shows all holdings in source order. Bars show contributions to variance. A negative share offsets portfolio risk. Sector and issuer exposures require holdings look-through."
                elif k == "holdings":
                    for h, v in enumerate(a[idx * 5 : idx * 5 + 5]):
                        call(
                            178 + h * 100,
                            v["symbol"] + "   /   " + pc(v["weight"]),
                            v["justification"],
                        )
                    tip = "Source rationale refers to the original allocation model. Its zero-interest assumption differs from the dated cash replay."
                elif k == "market":
                    table(
                        ["Instrument", "Weight", "26w return", "Ann. vol."],
                        [
                            (
                                v["symbol"],
                                pc(v["weight"]),
                                pc(v.get("momentum_26w")),
                                pc(v.get("annualized_volatility")),
                            )
                            for v in a[idx * 10 : idx * 10 + 10]
                        ],
                        188,
                        41,
                    )
                    tip = "Adjusted trailing returns and annualised weekly volatility describe the instruments. A dash means no estimate. Neither measure is a forecast."
                elif k == "costs":
                    bars(
                        [
                            ("Invested P&L", r["invested_pnl"]),
                            ("Cash interest", r["cash_interest"]),
                            ("Trading costs", -r["trading_costs"]),
                            ("Net return", s["net"]),
                        ],
                        205,
                        60,
                    )
                    call(
                        481,
                        "Accounting bridge",
                        "Each component is measured against initial capital. Net return equals invested profit plus cash interest less trading costs, deducted once.",
                    )
                    call(
                        578,
                        "Cash and turnover",
                        f"Average opening cash was {pc(r['mean_opening_cash'])}. Risky assets traded per initial dollar totalled USD {r['risky_dollars_traded_per_initial_dollar']:.3f}.",
                    )
                    tip = "A dated Treasury proxy is not a guaranteed deposit yield. Actual custody terms, tax and execution may differ."
                elif k == "risk":
                    cards(
                        [
                            ("Max drawdown", pc(s["drawdown"]), "Weekly marks"),
                            ("Worst week", pc(r["worst_week"]), "Historical replay"),
                            (
                                "Expected shortfall",
                                pc(r["weekly_expected_shortfall"]),
                                "Weekly loss measure",
                            ),
                        ]
                    )
                    label(M, 300, "Named shocks   /   hypothetical return", dark)
                    bars(list(p["declared_shocks"].items()), 353, 56)
                    call(
                        565,
                        "Two volatility measures",
                        f"Replay volatility was {pc(r['annualized_volatility'])} annualised. The current allocation model estimates {pc(s['volatility'])}. The replay includes changing positions.",
                    )
                    tip = r["tail_convention"]
                elif k in ("scenario", "planning"):
                    rows = sorted(p["projections"].values(), key=lambda x: x["weeks"])
                    table(
                        ["Horizon", "P05", "Median", "P95", "Loss freq."],
                        [
                            (
                                str(v["weeks"]) + " weeks",
                                *[
                                    pc(v[key])
                                    for key in (
                                        "p05_return",
                                        "median_return",
                                        "p95_return",
                                        "loss_frequency",
                                    )
                                ],
                            )
                            for v in rows
                        ],
                        181,
                        35,
                    )
                    lo = min(v["p05_return"] for v in rows)
                    hi = max(v["p95_return"] for v in rows)

                    def coord(v):
                        return M + 96 + (CW - 113) * (v - lo) / (hi - lo or 1)

                    label(
                        M,
                        389,
                        "Simulated return intervals   /   dot marks median",
                        dark,
                    )
                    for h, v in enumerate(rows):
                        z = 432 + h * 33
                        tx(M, z - 5, str(v["weeks"]) + " weeks", 9, "M", fg)
                        rule(
                            coord(v["p05_return"]),
                            z,
                            coord(v["p95_return"]),
                            z,
                            accent,
                            3,
                        )
                        circle(coord(v["median_return"]), z, 4, fg)
                    tx(M + 96, 565, pc(lo), 8, "M", sub)
                    tx(W - M, 565, pc(hi), 8, "M", sub, "right")
                    call(
                        602,
                        "Funding review"
                        if k == "planning"
                        else "Reading the distribution",
                        "Check the lower percentile against scheduled withdrawals. Personal shortfall cannot be calculated without liabilities."
                        if k == "planning"
                        else "P05 and P95 bound the middle 90% of simulated returns. Loss frequency counts paths ending below starting capital.",
                    )
                    tip = "Conditional simulations are neither calibrated probabilities nor guarantees. The lower percentile is not a worst case."
                elif k == "strategy":
                    rows = (t["strategies"] + t["benchmarks"])[idx * 7 : idx * 7 + 7]
                    table(
                        ["Frozen series", "Total", "CAGR", "Vol.", "Drawdown"],
                        [
                            (
                                v["name"].replace("_", " "),
                                *[
                                    pc(v["metrics"][key])
                                    for key in (
                                        "total_return",
                                        "cagr",
                                        "volatility",
                                        "max_drawdown",
                                    )
                                ],
                            )
                            for v in rows
                        ],
                        174,
                        27,
                    )
                    v = rows[0]
                    label(
                        M,
                        427,
                        v["name"].replace("_", " ") + "   /   wealth per dollar",
                        dark,
                    )
                    nav = [1] + [h[1] for h in v["history"]]
                    with C.element(
                        "Figure", marked=True, alt=f"Wealth from 1 to {nav[-1]:.4f}"
                    ):
                        linechart(
                            M,
                            455,
                            CW,
                            195,
                            [("", nav, accent)],
                            low=min(nav) - 0.001,
                            high=max(nav) + 0.001,
                            dark=dark,
                            fmt=lambda x: f"{x:.3f}",
                        )
                    tip = f"Frozen on {ev['freeze_date']}. {ev['sessions']} sessions, {ev['cost_bps']} bp cost setting and {pc(ev['cash_yield'])} cash yield. Separate from the weekly candidate."
                elif k in ("correlation", "covariance", "rolling", "scatter"):
                    from publication_analytics import exhibits

                    tip = exhibits(
                        k,
                        idx,
                        t,
                        (
                            tx,
                            box,
                            label,
                            linechart,
                            rule,
                            circle,
                            fg,
                            sub,
                            accent,
                            bad,
                            dark,
                        ),
                    )
                elif k in ("issuers", "balance"):
                    approved = data["private_review"]
                    label(
                        M,
                        179,
                        "Reviewed evidence   /   " + approved["as_of"][:10],
                        dark,
                    )
                    if k == "issuers":
                        table(
                            ["Issuer identifier", "Capital share"],
                            [
                                (name, pc(v))
                                for name, v in approved["issuers"][
                                    9 * idx : 9 * idx + 9
                                ]
                            ],
                            218,
                            40,
                        )
                    else:
                        table(
                            ["Currency", "Asset PV", "Liability PV", "Net PV"],
                            [
                                (
                                    ccy,
                                    *[
                                        f"{row[key]:,.2f}"
                                        for key in (
                                            "asset_pv",
                                            "liability_pv",
                                            "net_pv",
                                        )
                                    ],
                                )
                                for ccy, row in sorted(approved["balances"].items())[
                                    9 * idx : 9 * idx + 9
                                ]
                            ],
                            218,
                            40,
                        )
                    tx(M, 651, approved["source"], 8, "M", sub, maxw=CW)
                    tip = (
                        "Reviewed capital holdings exclude base cash. Economic exposure can differ."
                        if k == "issuers"
                        else "Present values by original currency. No cross-currency netting or conversion. The balance sheet is separate from the model paths."
                    )
                elif k == "performance":
                    group = (t["strategies"] + t["benchmarks"])[idx * 3 : idx * 3 + 3]
                    for h, v in enumerate(group):
                        z = 169 + 170 * h
                        name = v["name"].replace("_", " ")
                        label(M, z, name, dark)
                        nav = np.array([1] + [a[1] for a in v["history"]])
                        losses = np.array([0] + [a[2] for a in v["history"]])
                        for col_index, (series, desc) in enumerate(
                            ((nav, "USD per dollar"), (losses, "Drawdown"))
                        ):
                            x = M + col_index * 250
                            tx(x, z + 19, desc, 8, "IB", sub)
                            linechart(
                                x,
                                z + 37,
                                230,
                                112,
                                [("", series, accent if not col_index else bad)],
                                low=min(series) - 0.0001,
                                high=max(series) + 0.0001,
                                yticks=3,
                                dark=dark,
                                fmt=(lambda v: f"{v:.2f}")
                                if not col_index
                                else (lambda v: f"{v:.1%}"),
                            )
                    tip = "Daily wealth includes initial capital. Drawdown is relative to each series' running peak. Vertical scales vary by series. Review the aligned table for absolute comparisons."
                elif k == "macro":
                    f = data["forecast"]
                    if f:
                        q = f["prediction"]
                        labels = [x.replace("_", " ").title() for x in f["regimes"]]
                        table(
                            ["Regime", "Shadow", "Baseline"],
                            [
                                (key, pc(x), pc(y))
                                for key, x, y in zip(
                                    labels, q["probabilities"], q["baseline"]
                                )
                            ],
                            180,
                        )
                        label(
                            M,
                            381,
                            "Deviation from baseline   /   probability difference",
                            dark,
                        )
                        bars(
                            list(
                                zip(
                                    labels,
                                    [
                                        x - y
                                        for x, y in zip(
                                            q["probabilities"], q["baseline"]
                                        )
                                    ],
                                )
                            ),
                            424,
                        )
                        call(
                            601,
                            "Signal status",
                            "Full input set available."
                            if f["strict_full_input_available"]
                            else "Full input set unavailable. Treat the signal as incomplete.",
                        )
                    else:
                        call(
                            190,
                            "Unavailable",
                            "No matching daily forecast was verified.",
                        )
                    tip = "Regime probabilities describe model states. They do not measure recession probability or authorise allocation changes."
                elif k == "lifecycle":
                    review = data["review"]
                    table(
                        ["Model", "State", "Sample"],
                        [
                            (v["model_id"], v["state"].replace("_", " "), v["sample"])
                            for v in review["models"][10 * idx : 10 * idx + 10]
                        ],
                        179,
                        36,
                    )
                    call(
                        600,
                        "Recorded review",
                        str(review["executed_at"])
                        + "   /   "
                        + review["decision"].replace("_", " "),
                    )
                    tip = "Sample units depend on model family. Weekly allocations use replay weeks. Classifier evidence counts mature labels. A larger sample does not imply approval."
                elif k in ("methodology", "limitations"):
                    label(M, 179, "Weekly source   /   " + w["research_id"][:16], dark)
                    text = (
                        w["methodology"]
                        if k == "methodology"
                        else "\n\n".join(w["limitations"])
                    )
                    para(M, 218, text, CW, 10, 15, "I", fg, 445)
                    tip = "The weekly simulation assumes zero cash yield. The matched cash diagnostic separately credits dated proxy interest. Neither represents realised account performance."
                elif k == "model":
                    cl = t["classifier"]
                    score = cl["evaluation_brier"]
                    review = data["review"]
                    if all(score.get(key) is not None for key in ("model", "baseline")):
                        cards(
                            [
                                ("Model", f"{score['model']:.4f}", "Brier score"),
                                ("Baseline", f"{score['baseline']:.4f}", "Brier score"),
                                (
                                    "Matured",
                                    str(cl["evaluation_mature_forecasts"]),
                                    "Forecasts",
                                ),
                            ]
                        )
                        call(
                            311,
                            "Forecast skill",
                            "Lower Brier scores indicate smaller probability errors. "
                            + (
                                "The model failed to beat the baseline."
                                if score["model"] >= score["baseline"]
                                else "The model scored better in this sample only."
                            ),
                        )
                    else:
                        call(
                            185,
                            "Insufficient evidence",
                            "Paired mature scores are missing.",
                        )
                    if spec.edition == "Technical":
                        equation(
                            4,
                            M,
                            393,
                            "Mean of the sum of squared errors across four regimes",
                        )
                    call(
                        431,
                        "Weekly lifecycle decision",
                        review["decision"].replace("_", " ")
                        if review
                        else "No matching review.",
                    )
                    if review:
                        para(
                            M,
                            527,
                            ", ".join(review.get("blockers", [])).replace("_", " ")
                            or "No blockers recorded.",
                            CW,
                            10,
                            15,
                            "I",
                            sub,
                            124,
                        )
                    tip = "Overlapping forecast horizons reduce independent evidence. A review receipt is not an independent model promotion."
                elif k in ("terms", "math"):
                    formulas = [
                        (
                            "Compound growth",
                            "CAGR = (NAV[T] / NAV[0])^(252/T) - 1",
                            "T counts daily sessions. This annualisation excludes external flows.",
                        ),
                        (
                            "Annual volatility",
                            "sigma = sqrt(252) x sample_sd(r)",
                            "r denotes simple daily returns in the frozen test.",
                        ),
                        (
                            "Drawdown",
                            "DD[t] = NAV[t] / max(NAV[0:t]) - 1",
                            "The running peak includes initial capital. Minimum drawdown is reported with its sign.",
                        ),
                        (
                            "Signed variance share",
                            "RC[i] = w[i] (Sigma w)[i] / (w transpose Sigma w)",
                            "Sigma denotes covariance. Shares sum to one for positive portfolio variance.",
                        ),
                    ]
                    if k == "terms":
                        formulas = [
                            (
                                "Basis point",
                                "1 bp = 0.01 percentage points",
                                "Return differences use full precision before rounding.",
                            ),
                            (
                                "Risk and dispersion",
                                "P05 < median < P95 for distinct quantiles",
                                "Percentiles can coincide. A percentile is not an insured floor.",
                            ),
                            (
                                "Annualisation",
                                "Weekly and daily clocks differ",
                                "Daily measures use trading sessions. Weekly marks can miss interim drawdowns.",
                            ),
                            (
                                "Cash",
                                "USD proxy versus model assumption",
                                "Only the matched weekly comparison applies dated proxy interest.",
                            ),
                        ]
                    for h, (key, expr, msg) in enumerate(formulas):
                        z = 180 + 123 * h
                        label(M, z, key, dark)
                        if k == "math":
                            equation(h, M, z + 16, expr)
                        else:
                            tx(M, z + 24, expr, 11, "M", fg, maxw=CW)
                        para(M, z + 54, msg, CW, 9.5, 14, "I", sub, 45)
                    if k == "math":
                        tip = "Weights refer to the current allocation, not realised execution. Daily volatility uses sample dispersion with T minus one degrees of freedom."
                    else:
                        tip = "The four-state Brier score sums squared errors across regimes before averaging mature forecasts. Overlap limits independence."

                elif k == "evidence":
                    for h, (key, val) in enumerate(
                        [
                            ("Weekly research", w["research_id"]),
                            ("Daily run", t["run_id"]),
                            ("Input snapshot", identity["snapshot"]),
                            ("Publication", identity["id"]),
                        ]
                    ):
                        label(M, 174 + h * 59, key, dark)
                        tx(M, 193 + h * 59, val, 8, "M", fg, maxw=CW)
                    tx(
                        M,
                        411,
                        "Source vintages   /   "
                        + str(w.get("generated_at", "unavailable"))[:19]
                        + "   /   "
                        + str(t.get("generated_at", "unavailable"))[:19],
                        8,
                        "M",
                        sub,
                        maxw=CW,
                    )
                    label(M, 435, "Limits and disclosures", dark)
                    para(
                        M,
                        452,
                        "\n".join(identity["warnings"]),
                        CW,
                        9.3,
                        14,
                        "I",
                        fg,
                        220,
                    )
                    tip = f"REGIME   /   {identity['version']}   /   {spec.appearance}. Generated from recorded research. Consult the original sealed reports for full source methodology and assumptions."
                else:
                    raise ValueError("Unknown section")
                if data.get("private_review") and k == "capital":
                    tip = "Signed variance shares measure contributions to portfolio risk. See the issuer exhibit for reviewed underlying capital exposure."
                call(700, "Interpretation", tip)
            finish()
        start(n, "close", "Closing statement", True)
        with C.artifact():
            monogram(W / 2, 189, 33)
            track(W / 2, 241, "REGIME", 30, "gold", 7, "S", "center")
            track(W / 2, 291, "SOVEREIGN PUBLICATIONS", 9, "mist", 2.8, "IB", "center")
            rule(W / 2 - 100, 322, W / 2 + 100, 322, "gold", 0.7)
            tx(
                W / 2,
                345,
                "Intelligence with perspective.",
                21,
                "SI",
                "light",
                "center",
            )
            globe(W / 2, 512, 100)
            rule(M, 684, W - M, 684, "gold", 0.7)
        with C.element("P", marked=True):
            tx(M, 705, "SOVEREIGN HYBRID  /  VERSION 1.0", 9.4, "M", "gold")
            para(
                M,
                731,
                "PRIVATE RESEARCH ONLY. Historical diagnostics and hypothetical scenarios do not establish future returns. No trading or investment authority is conferred.",
                CW,
                10.4,
                15,
                "I",
                "mist",
            )
            tx(M, 784, "REGIME | SOVEREIGN INTELLIGENCE", 8, "M", "mist")
        finish()
        C.save()
        return output.getvalue()
