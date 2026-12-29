"""Immutable fresh adjusted-market and ALFRED-vintage capture for shadow training."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from assetuniverse import DIVERSIFIED_ASSETS
from macrovintage import MacroVintageData
from productreport import private_write
from tradingcalendar import TradingCalendar


def usable_session(now, publication_minutes=15):
    if now.tzinfo is None:
        raise ValueError("Aware capture clock required")
    close = TradingCalendar().latest_completed_session(
        now - timedelta(minutes=publication_minutes)
    )
    if close is None:
        raise ValueError("No completed session")
    return close.tz_convert("America/New_York").tz_localize(None).normalize()


def validate_prices(prices, session, *, required_symbols=None):
    import pandas_market_calendars as mcal

    if (
        not isinstance(prices.index, pd.DatetimeIndex)
        or prices.index.tz is not None
        or not prices.index.is_unique
        or not prices.index.is_monotonic_increasing
    ):
        raise ValueError("Ordered unique naive market sessions required")
    prices = prices.loc[prices.index <= pd.Timestamp(session)].copy()
    symbols = list(DIVERSIFIED_ASSETS if required_symbols is None else required_symbols)
    if not symbols or len(symbols) != len(set(symbols)):
        raise ValueError("Explicit unique capture symbols required")
    missing = set(symbols) - set(prices)
    if missing:
        raise ValueError("Missing core instruments: " + ",".join(sorted(missing)))
    values = prices[symbols].to_numpy(dtype=float)
    if np.isinf(values).any() or np.any(values[np.isfinite(values)] <= 0):
        raise ValueError("Invalid adjusted prices")
    if prices.empty or prices.index[-1] != pd.Timestamp(session):
        raise ValueError("Latest usable completed session missing")
    expected = mcal.get_calendar("NYSE").schedule(prices.index[0], session).index
    if not prices.index.equals(expected):
        raise ValueError("Missing or extra exchange sessions; no filling permitted")
    if prices[symbols].iloc[-1].isna().any():
        raise ValueError("Stale or missing latest core-instrument observation")
    if len(prices) < 1260:
        raise ValueError("At least five years of observed market sessions required")
    return prices


def archived_window(days, columns, pointer):
    """Read only the immediately preceding completed USD research capture."""
    from strategy_integrity import strict_json, file_hash

    latest = strict_json(pointer)
    expected = str(days[-1].date())
    if latest["market_session"] != expected or file_hash(latest["bundle"]) != latest["bundle_sha256"]:
        raise ValueError("Prior dashboard bundle mismatch")
    bundle = strict_json(latest["bundle"])
    report = strict_json(bundle["training_report"])
    if report["market_session"] != expected or file_hash(bundle["capture"]) != report["capture_sha256"]:
        raise ValueError("Prior capture mismatch")
    capture = strict_json(bundle["capture"])
    path = Path(bundle["capture"]).parent / "prices.csv"
    if (capture["price_session"] != expected or capture["base_currency"] != "USD"
            or file_hash(path) != capture["files"]["prices.csv"]):
        raise ValueError("Prior price hash or session mismatch")
    panel = pd.read_csv(path, index_col=0, parse_dates=True)
    if not panel.index.is_unique or not panel.index[-len(days):].equals(days):
        raise ValueError("Invalid archived sessions")
    return panel.loc[days, columns], report["capture_sha256"]


def recover_provider_session(prices, session, download, root, *, pointer=None):
    """Retry a single omitted penultimate close, never interpolate or carry prices."""
    import pandas_market_calendars as mcal

    calendar = mcal.get_calendar("NYSE")
    days = calendar.schedule(session - pd.Timedelta(days=14), session).index
    if (len(days) < 5 or days[-1] != session or prices.empty
            or prices.index[-1] != session or not prices.index.is_unique
            or not prices.index.is_monotonic_increasing or not prices.columns.is_unique
            or not days[-5:].difference(prices.index).equals(days[-2:-1])):
        return prices, []
    start, missing = days[-5], days[-2]
    raw = download(list(prices.columns), start=str(start.date()), end=str(session.date()),
                   auto_adjust=True, threads=False, progress=False, timeout=20)
    if raw.empty:
        raise ValueError("No provider response for missing session")
    retry = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    retry.index = pd.DatetimeIndex(retry.index).tz_localize(None)
    if (not retry.index.equals(days[-5:-1]) or not retry.columns.is_unique
            or set(retry.columns) != set(prices.columns)):
        raise ValueError("Incomplete provider retry window")
    retry = retry[prices.columns]
    source = "provider"
    if pointer is not None and retry.iloc[-1].isna().all():
        archived, digest = archived_window(days[-5:-1], prices.columns, pointer)
        if not np.allclose(archived.iloc[:-1], retry.iloc[:-1], rtol=1e-7, atol=0):
            raise ValueError("Prior capture adjustment mismatch")
        retry = archived
        source = "archive-" + digest
    values = retry.to_numpy(dtype=float)
    if (not np.isfinite(values).all() or (values <= 0).any()
            or not np.allclose(values[:-1], prices.loc[days[-5:-2]].to_numpy(dtype=float),
                               rtol=1e-7, atol=0)):
        raise ValueError("Conflicting or invalid adjusted prices in provider retry")
    evidence = root / f"adjusted-close-{source}.csv"
    private_write(evidence, retry.to_csv())
    print(f"Recovered {missing.date()} from {source} with three matching sessions.", flush=True)
    return pd.concat([prices, retry.loc[[missing]]]).sort_index(), [evidence]


def recover_latest_close(prices, session, download, root):
    """Retry a missing final provider close only against matching adjusted history."""
    import pandas_market_calendars as mcal

    if prices.empty or not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        return prices, []
    if not prices.columns.is_unique or not set(DIVERSIFIED_ASSETS).issubset(prices):
        return prices, []
    if prices.index[-1] == session and not prices.loc[session, list(DIVERSIFIED_ASSETS)].isna().any():
        return prices, []
    days = mcal.get_calendar("NYSE").schedule(session - pd.Timedelta(days=14), session).index
    if (len(days) < 4 or days[-1] != session or prices.index[-1] not in days[-2:]
            or not days[:-1].isin(prices.index).all()):
        return prices, []
    original = prices.reindex(days)[list(DIVERSIFIED_ASSETS)]
    missing = list(original.columns[original.iloc[-1].isna()])
    if not missing:
        return prices, []
    raw = download(missing, start=str(days[0].date()), end=str((session + pd.Timedelta(days=1)).date()),
                   auto_adjust=True, threads=False, progress=False, timeout=20)
    if raw.empty:
        raise ValueError("Latest close retry returned no observations")
    retry = raw["Close"]
    if isinstance(retry, pd.Series) and len(missing) == 1:
        retry = retry.to_frame(missing[0])
    retry.index = pd.DatetimeIndex(retry.index).tz_localize(None)
    if (not retry.index.equals(days) or not retry.columns.is_unique
            or set(retry.columns) != set(missing)):
        raise ValueError("Incomplete latest close retry")
    values = retry[missing].to_numpy(dtype=float)
    if (not np.isfinite(values).all() or (values <= 0).any()
            or not np.allclose(values[:-1], original[missing].iloc[:-1].to_numpy(dtype=float),
                               rtol=1e-7, atol=0)):
        raise ValueError("Conflicting or incomplete latest adjusted closes")
    result = prices.copy()
    result.loc[session, missing] = values[-1]
    evidence = root / "latest-adjusted-close-retry.csv"
    private_write(evidence, retry.to_csv())
    return result, [evidence]


def capture(output, base_macro_manifest, *, clock=None, global_panel_manifest=None):
    import yfinance as yf
    from fetch_strategy_macro import SERIES, fetch_series

    now = clock() if clock else datetime.now(timezone.utc)
    session = usable_session(now)
    root = Path(output) / now.strftime("%Y%m%dT%H%M%S%fZ")
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    yf.set_tz_cache_location(str(root / "provider-cache"))
    from investmentcatalog import catalogue
    cat = catalogue()
    if global_panel_manifest is None and any(cat[s].listing_currency != "USD" for s in DIVERSIFIED_ASSETS):
        raise ValueError("Native-currency capture requires qualified global_market_panel prices and FX provenance")
    symbols = list(dict.fromkeys([*DIVERSIFIED_ASSETS, *[s for s, i in cat.items() if i.listing_currency == "USD"]]))
    extra_files = []
    if global_panel_manifest is not None:
        from global_market_panel import capture_manifest
        from global_asset_registry import load_registry
        prices, extra_files = capture_manifest(global_panel_manifest, root, load_registry())
        raw = None
    else:
        raw = yf.download(
            symbols,
            start="2010-01-01",
            end=str((session + pd.Timedelta(days=1)).date()),
            auto_adjust=True,
            threads=False,
            progress=False,
            timeout=20,
        )
    if raw is not None and raw.empty:
        raise RuntimeError("Market provider returned no data; capture is incomplete")
    if raw is not None:
        prices = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    prices.index = pd.DatetimeIndex(prices.index).tz_localize(None)
    if raw is not None:
        prices, extra_files = recover_provider_session(
            prices, session, yf.download, root, pointer=Path("var/dashboard-live/latest.json"))
        prices, recovered = recover_latest_close(prices, session, yf.download, root)
        extra_files.extend(recovered)
    prices = validate_prices(prices, session)
    private_write(root / "prices.csv", prices.to_csv())
    print(
        f"Market snapshot: {len(prices)} sessions through {session.date()}; {len(prices.columns)} instruments.",
        flush=True,
    )
    base = json.loads(Path(base_macro_manifest).read_text())
    manifest = {
        "status": "ACTUAL_FRED_RELEASES",
        "retrieved_at": now.isoformat(),
        "cutoff": str(session.date()),
        "series": {},
    }
    for key in SERIES:
        item = base["series"][key]
        old = MacroVintageData.from_csv(
            Path(item["path"]), expected_sha256=item["sha256"]
        ).releases[["date", "realtime_start", "value"]]
        if session > pd.Timestamp(base["cutoff"]):
            new = fetch_series(
                key, str(session.date()), realtime_start=base["cutoff"]
            ).releases[["date", "realtime_start", "value"]]
            merged = pd.concat([old, new], ignore_index=True)
            duplicate = merged[
                merged.duplicated(["date", "realtime_start"], keep=False)
            ]
            if (
                len(duplicate)
                and (
                    duplicate.groupby(["date", "realtime_start"]).value.nunique(
                        dropna=False
                    )
                    > 1
                ).any()
            ):
                raise ValueError(
                    "Conflicting archived vintage keys; source requires review"
                )
            merged = merged.drop_duplicates(["date", "realtime_start"])
        else:
            merged = old
        data = MacroVintageData(merged[merged.realtime_start <= session])
        target = root / f"{key}.csv"
        info = data.freeze(target)
        target.chmod(0o600)
        manifest["series"][key] = info
        print(f"{key}: {len(data.releases)} point-in-time vintage records.", flush=True)
    private_write(root / "macro-manifest.json", json.dumps(manifest, indent=2))
    files = [
        root / "prices.csv",
        root / "macro-manifest.json",
        *[root / f"{k}.csv" for k in SERIES],
        *extra_files,
    ]
    ready = {
        "status": "CAPTURED_FOR_SHADOW_TRAINING",
        "captured_at": now.isoformat(),
        "price_session": str(session.date()),
        "publication_buffer_minutes": 15,
        "base_currency": "USD",
        "universe_contract": __import__("global_asset_registry").load_registry().payload(),
        "prices": str(root / "prices.csv"),
        "macro_manifest": str(root / "macro-manifest.json"),
        "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        "limitations": [
            "Adjusted vendor price histories may reflect subsequent corporate-action adjustments.",
            "Retrospectively selected universe; historical coverage is not pristine prospective evidence.",
            "No ongoing scheduler or order submission.",
        ],
    }
    private_write(root / "capture.json", json.dumps(ready, indent=2))
    print(
        json.dumps(
            {"capture": str(root / "capture.json"), "session": str(session.date())}
        ),
        flush=True,
    )
    return root / "capture.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("var/strategy-training-snapshots")
    )
    parser.add_argument(
        "--base-macro-manifest",
        type=Path,
        default=Path("var/research/smart-macro-vintages/manifest.json"),
    )
    parser.add_argument("--global-panel-manifest", type=Path,
                        help="Qualified timestamped global quotes/FX and valuation manifest")
    args = parser.parse_args()
    capture(args.output, args.base_macro_manifest, global_panel_manifest=args.global_panel_manifest)


if __name__ == "__main__":
    main()
