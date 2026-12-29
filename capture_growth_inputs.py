"""Capture additional benchmark health-care history and public RSS headlines."""

from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import yfinance as yf

from market_news import fetch_news
from strategy_integrity import file_hash
from strategy_receipts import atomic_json
from strategy_training_data import usable_session
from assetuniverse import DIVERSIFIED_ASSETS
from productreport import private_write
import numpy as np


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


def capture_growth_inputs():
    root = Path("var/growth-resilience-data") / datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    root.mkdir(parents=True, mode=0o700)
    session = usable_session(datetime.now(timezone.utc))
    yf.set_tz_cache_location(str(root / "provider-cache"))
    raw = yf.download(
        "XLV",
        start="2010-01-01",
        end=str((session + pd.Timedelta(days=1)).date()),
        auto_adjust=True,
        progress=False,
        threads=False,
        timeout=20,
    )
    if raw.empty:
        raise ValueError("No XLV market history received")
    close = raw["Close"]
    close.columns = ["XLV"] if isinstance(close, pd.DataFrame) else close.name
    close = close.loc[:session]
    close, evidence = recover_provider_session(
        close, session, yf.download, root, pointer=Path("var/dashboard-live/latest.json"))
    import pandas_market_calendars as mcal
    if close.empty or not close.index.equals(mcal.get_calendar("NYSE").schedule(close.index[0], session).index):
        raise ValueError("Incomplete healthcare exchange sessions")
    if (
        close.index[-1].date() != session.date()
        or close.isna().any().any()
        or (close <= 0).any().any()
    ):
        raise ValueError("Incomplete healthcare price history")
    close.to_csv(root / "XLV-adjusted.csv")
    news = fetch_news()
    atomic_json(root / "news.json", news)
    atomic_json(
        root / "capture.json",
        {
            "market_session": str(session.date()),
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "price_source": "Yahoo Finance adjusted daily close",
            "prices_sha256": file_hash(root / "XLV-adjusted.csv"),
            "recovery": {p.name: file_hash(p) for p in evidence},
            "news_sha256": file_hash(root / "news.json"),
        },
    )
    atomic_json("var/growth-resilience-data/latest.json", {"root": str(root)})
    print("Healthcare observations:", len(close), "through", session.date())
    print(
        "News:",
        news["status"],
        "headlines",
        len(news["headlines"]),
        "sources",
        [(s["source"], s["status"]) for s in news["sources"]],
    )

    return root


if __name__ == "__main__":
    capture_growth_inputs()
