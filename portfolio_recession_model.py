"""Point-in-time U.S. recession research and aligned historical portfolio paths."""

from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from global_market_calendar import schedule
from macrovintage import MacroVintageData
from pilot_release import contained
from strategy_integrity import file_hash, fingerprint, strict_json

SOURCE = "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions"
# NBER peak is the last expansion month; trough is the last recession month.
EPISODES = (
    ("1960-04", "1961-02"), ("1969-12", "1970-11"), ("1973-11", "1975-03"),
    ("1980-01", "1980-07"), ("1981-07", "1982-11"), ("1990-07", "1991-03"),
    ("2001-03", "2001-11"), ("2007-12", "2009-06"), ("2020-02", "2020-04"),
)
HORIZONS = (0, 3, 6, 12)
MIN_TRAIN_EPISODES = 3
MIN_TEST_EPISODES = 2


def episode_ids(start, end):
    return tuple(peak for peak, trough in EPISODES
                 if start <= pd.Period(trough, "M") and end > pd.Period(peak, "M"))


def sealed_inputs(root):
    manifest = strict_json(root / "snapshot-manifest.json")
    launch = strict_json(root / "launch.json")
    directory = contained(root, launch["capture"]).parent
    names = ("DGS10.csv", "DGS3MO.csv", "UNRATE.csv", "prices.csv")
    inputs = {}
    hashes = {}
    for name in names:
        relative = (directory / name).relative_to(root).as_posix()
        path = contained(root, relative)
        digest = manifest["files"][relative]
        data = (pd.read_csv(path, index_col=0, parse_dates=True) if name == "prices.csv"
                else MacroVintageData.from_csv(path, expected_sha256=digest))
        if file_hash(path) != digest:
            raise ValueError("Recession evidence checksum mismatch")
        inputs[name] = data
        hashes[name] = digest
    return manifest["market_session"], inputs, hashes


def features(inputs, day, *, cutoff=None):
    stamp = cutoff or (pd.Timestamp(day).tz_localize("America/New_York") + pd.Timedelta(hours=16))
    ten, three, jobs = (inputs[name].as_of(stamp) for name in ("DGS10.csv", "DGS3MO.csv", "UNRATE.csv"))
    spread = (ten - three).loc[:day].dropna()
    recent = spread.loc[pd.Timestamp(day)-pd.Timedelta(days=34):]
    jobs = jobs.dropna().loc[:day]
    if (len(recent) < 10 or len(jobs) < 6
            or (pd.Timestamp(day)-recent.index[-1]).days > 7
            or (pd.Timestamp(day)-jobs.index[-1]).days > 70):
        return None
    return [float(recent.mean()), float(jobs.iloc[-3:].mean()-jobs.iloc[-6:-3].mean())]


def fit_predict(x, y, target, *, columns):
    x, target = x[:, :columns], np.asarray(target)[:columns]
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale < 1e-8] = 1.
    design = np.column_stack((np.ones(len(x)), (x-mean)/scale))

    def loss(beta):
        score = design @ beta
        penalty = np.r_[0., beta[1:]]
        return (np.mean(np.logaddexp(0, score)-y*score)+.025*(penalty@penalty),
                design.T@(expit(score)-y)/len(y)+.05*penalty)

    result = minimize(loss, np.zeros(columns+1), jac=True, method="BFGS")
    if not result.success:
        raise ValueError("Recession logistic fit did not converge")
    return float(expit(np.r_[1., (target-mean)/scale]@result.x))


def forecast_diagnostics(inputs, session, cutoff=None):
    """Expanding validation with a 24-month outcome maturity embargo."""
    final = pd.Period(session, "M")
    first = max(pd.Period(data.releases.date.min(), "M") for name, data in inputs.items() if name != "prices.csv")
    if first < pd.Period("1959-01", "M"):
        raise ValueError("Vintage coverage precedes the bundled NBER chronology")
    samples = []
    for period in pd.period_range(first, final-1, freq="M"):
        row = features(inputs, period.end_time.normalize())
        if row is not None:
            samples.append((period, row))
    current = features(inputs, session, cutoff=cutoff)
    diagnostics = {}
    for h in HORIZONS:
        periods = [p for p, _ in samples]
        x = np.asarray([row for _, row in samples])
        ids = [episode_ids(p, p+h) for p in periods]
        y = np.array([bool(v) for v in ids], dtype=float)
        train_count = 0
        test_ids = set()
        scores = []
        for i, period in enumerate(periods):
            if period+h+24 >= final:
                break
            eligible = [j for j in range(i) if periods[j]+h+24 < period]
            unique = {episode for j in eligible for episode in ids[j]}
            if len(eligible) < 120 or len(unique) < MIN_TRAIN_EPISODES:
                continue
            train_count = max(train_count, len(eligible))
            test_ids.update(set(ids[i])-unique)
            scores.append((y[i], fit_predict(x[eligible], y[eligible], x[i], columns=2),
                           fit_predict(x[eligible], y[eligible], x[i], columns=1), float(y[eligible].mean())))
        mature = [i for i,p in enumerate(periods) if p+h+24 < final]
        episode_count = len({v for i in mature for v in ids[i]})
        score_report = None
        probability = None
        if scores:
            actual, model, curve, base = np.asarray(scores).T
            brier = [float(np.mean((actual-guess)**2)) for guess in (model, curve, base)]
            clipped = np.clip(np.vstack((model, curve, base)),1e-8,1-1e-8)
            log_loss = -np.mean(actual*np.log(clipped)+(1-actual)*np.log1p(-clipped),axis=1)
            bias = float(abs(actual.mean()-model.mean()))
            score_report = dict(model_brier=brier[0], curve_brier=brier[1], base_rate_brier=brier[2],
                                model_log_loss=float(log_loss[0]),curve_log_loss=float(log_loss[1]),
                                base_rate_log_loss=float(log_loss[2]),absolute_calibration_bias=bias)
            if (current is not None and len(test_ids) >= MIN_TEST_EPISODES
                    and len(scores) >= 120 and brier[0] < min(brier[1:])
                    and log_loss[0] < min(log_loss[1:]) and bias <= .05):
                # Discrimination alone does not establish a validated uncertainty interval.
                probability = fit_predict(x[mature], y[mature], current, columns=2)
        diagnostics[str(h)] = dict(mature_months=len(mature), training_episodes=episode_count,
                                   largest_validation_training_set=train_count,
                                   test_months=len(scores), test_episodes=len(test_ids),
                                   scores=score_report, qualified_estimate=probability)
    return dict(feature_start=str(samples[0][0]) if samples else None, observations=len(samples),
                current_features=current, chronology=SOURCE, diagnostics=diagnostics,
                design="Ridge logistic research, month-end as-known Treasury spread and unemployment change; 24-month outcome embargo.")


def average_tail(losses, tail=.05):
    """Equal-weight expected shortfall with fractional mass at the cutoff."""
    ordered = np.sort(np.asarray(losses))[::-1]
    mass = tail*len(ordered)
    whole = int(mass)
    return float((ordered[:whole].sum()+(mass-whole)*ordered[whole])/mass)


@lru_cache(maxsize=8)
def weekly_closes(start, cutoff):
    stop = cutoff+pd.Timedelta(days=6)
    year = pd.Timedelta(days=365)
    chunks = [schedule("XNYS",day,min(day+year-pd.Timedelta(days=1),stop))
              for day in pd.date_range(start,stop,freq=year)]
    sessions = pd.concat(chunks).index
    expected = sessions.to_series().groupby(sessions.to_period("W-FRI")).last()
    return pd.DatetimeIndex(expected.loc[:pd.Period(cutoff,"W-FRI")])


def historical_paths(prices, weights, cutoff, weeks):
    """Actual aligned USD adjusted-close paths with current weights held fixed."""
    if (prices.index.tz is not None or not prices.index.is_unique or
            not prices.index.is_monotonic_increasing):
        raise ValueError("Prices require unique sorted dates")
    symbols = [s for s,w in weights.items() if s != "USD_CASH" and w > 0]
    if not set(symbols).issubset(prices):
        return dict(status="HOLDING_HISTORY_MISSING", observations=0, recession_episodes=[])
    rows = prices.loc[:cutoff, symbols]
    if rows.empty or pd.Timestamp(cutoff) not in rows.index:
        return dict(status="WEEKLY_CUTOFF_MISSING", observations=0, recession_episodes=[])
    expected = weekly_closes(rows.index[0],pd.Timestamp(cutoff))
    if pd.Timestamp(cutoff) not in expected:
        return dict(status="WEEKLY_CUTOFF_MISSING", observations=0, recession_episodes=[])
    closes = rows.reindex(expected)
    values = closes.to_numpy()
    periods = closes.index.to_period("W-FRI").asi8
    weighted = np.asarray([weights[s] for s in symbols])
    losses, drawdowns, by_episode = [], [], {}
    for start in range(len(values)-weeks):
        end = start+weeks
        block = values[start:end+1]
        if (periods[end]-periods[start] != weeks or not np.isfinite(block).all() or (block<=0).any()):
            continue
        wealth = (block/block[0])@weighted + weights.get("USD_CASH",0.)
        terminal = float(1-wealth[-1])
        drawdown = float(np.max(1-wealth/np.maximum.accumulate(wealth)))
        losses.append(terminal)
        drawdowns.append(drawdown)
        for episode in episode_ids(closes.index[start].to_period("M"), closes.index[end].to_period("M")):
            by_episode.setdefault(episode, []).append(terminal)
    # Overlapping windows are descriptive and carry no independent event claim.
    return dict(status="HISTORICAL_ONLY" if losses else "NO_COMPLETE_PATHS",
                weeks=weeks, observations=len(losses), recession_episodes=sorted(by_episode),
                historical_expected_shortfall=average_tail(losses) if len(losses)>=60 else None,
                historical_worst_drawdown=max(drawdowns, default=None),
                historical_episode_average_loss={k:float(np.mean(v)) for k,v in sorted(by_episode.items())},
                conditional_forecast_loss=None, expected_shortfall_95=None, forecast_drawdown=None)


def evidence(root, cutoff, proposals, cutoff_stamp=None):
    session, inputs, hashes = sealed_inputs(root)
    result = dict(market_session=session, price_as_of=cutoff, input_hashes=hashes,
                  forecast=forecast_diagnostics(inputs, session, cutoff_stamp),
                  paths={p["horizon"]: historical_paths(inputs["prices.csv"], p["weights"], cutoff,
                         13 if p["horizon"]=="short" else 52) for p in proposals.values()},
                  research_revisions={p["horizon"]:p["context"]["revision"] for p in proposals.values()})
    return {**result, "evidence_id": fingerprint(result)}
