"""Descriptive frozen performance diagnostics. No portfolio selection or refit."""

import numpy as np


def diagnostics(training):
    rows = training["strategies"] + training["benchmarks"]
    if not 1 <= len(rows) <= 10:
        raise ValueError("A maximum of ten series fits a matrix")
    names = [r["name"] for r in rows]
    if len(set(names)) != len(rows):
        raise ValueError("Ambiguous series")
    days = [[x[0] for x in r["history"]] for r in rows]
    if (
        len(days[0]) < 2
        or days[0] != sorted(set(days[0]))
        or any(v != days[0] for v in days)
    ):
        raise ValueError("Unaligned matrix")
    nav = np.array([[1.0, *(x[1] for x in r["history"])] for r in rows], dtype=float)
    if not np.isfinite(nav).all() or np.any(nav <= 0):
        raise ValueError("Invalid NAV")
    daily = nav[:, 1:] / nav[:, :-1] - 1
    cov = np.atleast_2d(np.cov(daily, ddof=1)) * 252
    vol = np.sqrt(np.diag(cov))
    denom = np.outer(vol, vol)
    corr = np.divide(cov, denom, out=np.full_like(cov, np.nan), where=denom > 0)
    if not np.allclose(
        vol, [r["metrics"]["volatility"] for r in rows], atol=1e-8, rtol=1e-8
    ):
        raise ValueError("Annual volatility mismatch")
    rolling = []
    if daily.shape[1] >= 64:
        for i, series in enumerate(daily):
            windows = np.lib.stride_tricks.sliding_window_view(series, 63)
            sd = windows.std(axis=1, ddof=1)
            rolling.append(
                dict(
                    total=nav[i, 63:] / nav[i, :-63] - 1,
                    ratio=np.divide(
                        windows.mean(axis=1) * np.sqrt(252),
                        sd,
                        out=np.full_like(sd, np.nan),
                        where=sd > 1e-12,
                    ),
                )
            )
    return dict(
        names=names,
        cov=cov,
        corr=corr,
        vol=vol,
        rolling=rolling,
        dates=days[0][62:],
        total=nav[:, -1] - 1,
    )


def exhibits(k, idx, t, brush):
    d = diagnostics(t)
    names = d["names"]
    tx, box, label, chart, rule, circle, fg, sub, up, down, dark = brush
    if k in ("correlation", "covariance"):
        corr = k == "correlation"
        matrix = d["corr"] if corr else d["cov"] * 10000
        limit = 1 if corr else max(float(np.max(abs(matrix))), 1e-10)
        unit = (
            "Correlation, unitless"
            if corr
            else "Annual covariance, percentage points squared"
        )
        label(52, 164, unit, dark)
        cell = min(46, 275 / len(names))
        left = (595 - cell * len(names)) / 2
        for i, name in enumerate(names):
            tx(
                52 + (i % 2) * 246,
                496 + (i // 2) * 28,
                f"{i + 1:02}   " + name.replace("_", " "),
                8.5,
                "I",
                fg,
                maxw=237,
            )
            tx(
                left - 18,
                205 + i * cell + cell / 2 - 4,
                str(i + 1),
                8,
                "M",
                sub,
                "center",
            )
            tx(left + i * cell + cell / 2, 189, str(i + 1), 8, "M", sub, "center")
            for j, v in enumerate(matrix[i]):
                tint = np.array([9, 96, 92] if v >= 0 else [157, 45, 65])
                strength = abs(v) / limit if np.isfinite(v) else 0
                rgb = (
                    np.rint(240 * (1 - strength) + tint * strength)
                    .astype(int)
                    .clip(0, 255)
                )
                shade = "#%02x%02x%02x" % tuple(rgb)
                x = left + j * cell
                y = 205 + i * cell
                box(x, y, cell - 1, cell - 1, shade)
                value = (
                    "—" if not np.isfinite(v) else f"{v:.2f}" if corr else f"{v:.1f}"
                )
                tx(
                    x + cell / 2,
                    y + cell / 2 - 4,
                    value,
                    7 if cell >= 35 else 6,
                    "M",
                    "#ffffff" if strength > 0.64 else "#101724",
                    "center",
                    cell - 2,
                )
        return (
            "Teal indicates positive values, red negative. Daily simple returns on identical dates. A dash denotes undefined correlation at zero variance."
            if corr
            else "Sample covariance uses T minus one, scaled by 252 and 10,000. Colour strength tracks absolute covariance relative to the largest cell. No missing observations filled."
        )
    if k == "scatter":
        x, y = d["vol"], d["total"]
        xmax = max(float(max(x)) * 1.12, 0.01)
        lo = min(float(min(y)), 0) - 0.01
        hi = max(float(max(y)), 0) + 0.01
        label(52, 170, "Total return vs annualised volatility", dark)
        for i in range(5):
            z = 220 + i * 58
            rule(106, z, 515, z, sub, 0.4)
            tx(98, z - 4, f"{hi - i * (hi - lo) / 4:.1%}", 8, "M", sub, "right")
            tx(106 + i * 409 / 4, 464, f"{i * xmax / 4:.1%}", 8, "M", sub, "center")
        for i, name in enumerate(names):
            px = 106 + 409 * x[i] / xmax
            py = 220 + 232 * (hi - y[i]) / (hi - lo)
            circle(px, py, 4, up if y[i] >= 0 else down)
            tx(px + 5, py - 10, str(i + 1), 8, "M", fg)
            tx(
                52 + (i % 2) * 246,
                506 + i // 2 * 30,
                f"{i + 1} {name.replace('_', ' ')}   {x[i]:.1%} / {y[i]:.1%}",
                8,
                "I",
                fg,
                maxw=237,
            )
        return "Each point is a frozen series. The key lists volatility then total return. Coincident points may overlap. The observed series do not define an efficient frontier."
    if k == "rolling":
        for h, row in enumerate(d["rolling"][idx * 3 : idx * 3 + 3]):
            z = 168 + 170 * h
            label(52, z, names[idx * 3 + h].replace("_", " "), dark)
            for i, (tag, values) in enumerate(
                [
                    ("63-session return", row["total"]),
                    ("Annualised Sharpe • zero cash", row["ratio"]),
                ]
            ):
                x = 52 + i * 249
                tx(x, z + 19, tag, 8, "IB", sub)
                if not np.isfinite(values).all() or (
                    i and t["evaluation"]["cash_yield"] != 0
                ):
                    tx(x, z + 60, "Unavailable for this window", 9, "I", sub)
                    continue
                chart(
                    x,
                    z + 36,
                    225,
                    112,
                    [("", values, up if not i else "blue" if dark else "blueD")],
                    low=min(0, min(values)) - 0.001,
                    high=max(0, max(values)) + 0.001,
                    yticks=3,
                    dark=dark,
                    zero=True,
                    fmt=(lambda a: f"{a:.1%}") if not i else (lambda a: f"{a:.1f}"),
                )
        return f"Trailing windows end {d['dates'][0]} to {d['dates'][-1]}. Sharpe uses daily sample dispersion and square root of 252. Overlapping windows are dependent. Zero dispersion suppresses the ratio."
    raise ValueError("Unknown exhibit")
