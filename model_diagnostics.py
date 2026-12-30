"""Chronological model monitoring and constrained research estimators."""

import math
import numpy as np
from scipy.stats import ks_2samp, wasserstein_distance
from scipy.spatial.distance import jensenshannon


def finite(x, ndim=1):
    a = np.asarray(x, float)
    if a.ndim != ndim or not a.size or not np.isfinite(a).all():
        raise ValueError("Missing or non-finite observations")
    return a


def window(
    origins,
    releases,
    maturity,
    cutoff,
    *,
    size=None,
    embargo=0,
    regimes=None,
    state=None,
):
    if (
        any(t.tzinfo is None for t in [*origins, *releases, *maturity, cutoff])
        or embargo < 0
        or (size is not None and (type(size) is not int or size < 1))
    ):
        raise ValueError("Require aware times and valid window")
    if list(origins) != sorted(set(origins)) or (
        state is not None and (regimes is None or len(regimes) != len(origins))
    ):
        raise ValueError("Misaligned or duplicate observations")
    ids = []
    for i, (t, r, m) in enumerate(zip(origins, releases, maturity, strict=True)):
        if r <= t < m < cutoff and (state is None or regimes[i] == state):
            ids.append(i)
    if embargo:
        ids = ids[:-embargo]
    return ids if size is None else ids[-size:]


def moments(values, half_life=None, *, recent=None):
    x = finite(values, 2)
    if len(x) < 2 or (
        half_life is not None and (not math.isfinite(half_life) or half_life <= 0)
    ):
        raise ValueError("Insufficient history or invalid decay")
    w = (
        np.ones(len(x))
        if half_life is None
        else np.exp2(-np.arange(len(x) - 1, -1, -1) / half_life)
    )
    w /= w.sum()
    if recent is not None:
        if type(recent) is not int or not 1 <= recent <= len(w):
            raise ValueError("Invalid hybrid window")
        w *= 0.5
        w[-recent:] += 0.5 / recent
    correction = 1 - w @ w
    if correction < 1e-12:
        raise ValueError("Insufficient effective observations")
    mu = w @ x
    cov = ((x - mu).T * w) @ (x - mu) / correction
    if not np.isfinite(cov).all() or np.linalg.eigvalsh(cov).min() < -1e-10:
        raise ValueError("Invalid covariance")
    return w, mu, cov, float(1 / (w @ w))


def normal_update(prior, variance, observations, noise, *, prior_end, dates):
    x = finite(observations)
    if (
        not np.isfinite([prior, variance, noise]).all()
        or min(variance, noise) <= 0
        or len(x) != len(dates)
        or sorted(set(dates)) != list(dates)
        or dates[0] <= prior_end
    ):
        raise ValueError("Invalid or overlapping evidence")
    precision = 1 / variance + len(x) / noise
    return (prior / variance + x.sum() / noise) / precision, 1 / precision


def transition_posterior(alpha, counts):
    a, n = finite(alpha, 2), finite(counts, 2)
    if (
        a.shape != n.shape
        or a.shape[0] != a.shape[1]
        or a.min() <= 0
        or n.min() < 0
        or np.any(n != np.floor(n))
    ):
        raise ValueError("Observed state transitions only")
    return (a + n) / (a + n).sum(axis=1, keepdims=True)


def adapt(old, estimate, rate, penalty, lower, upper):
    a, b = finite(old), finite(estimate)
    if (
        a.shape != b.shape
        or not np.isfinite([rate, penalty, lower, upper]).all()
        or not 0 <= rate <= 1
        or penalty < 0
        or not lower <= a.min() <= a.max() <= upper
    ):
        raise ValueError("Invalid research bounds")
    target = np.clip((b + penalty * a) / (1 + penalty), lower, upper)
    new = (1 - rate) * a + rate * target
    return new, float(np.linalg.norm(new - a) / max(np.linalg.norm(a), 1e-12))


def drift(reference, current):
    a, b = finite(reference), finite(current)
    if min(len(a), len(b)) < 13:
        raise ValueError("Insufficient sample")
    edges = np.unique(np.quantile(a, np.arange(1, 10) / 10))
    if a.min() == a.max():
        edges = np.array([a[0], np.nextafter(a[0], np.inf)])
    bins = np.r_[-np.inf, edges, np.inf]
    p, q = [np.histogram(v, bins)[0] + 0.5 for v in (a, b)]
    p, q = p / p.sum(), q / q.sum()
    psi = float((q - p) @ np.log(q / p))
    return dict(
        psi=psi,
        mean_shift=float((b.mean() - a.mean()) / a.std()) if a.std() > 0 else None,
        ks=float(ks_2samp(a, b, method="asymp").statistic),
        wasserstein=float(wasserstein_distance(a, b)),
        js=float(jensenshannon(p, q) ** 2),
        cusum_peak=float(abs(np.cumsum(b - a.mean())).max()),
        reference_quantiles=np.quantile(a, [0.1, 0.5, 0.9]).tolist(),
        current_quantiles=np.quantile(b, [0.1, 0.5, 0.9]).tolist(),
    )


def paired(challenger, control, *, block=4, family=1, seed=20261230):
    a, b = finite(challenger), finite(control)
    if (
        a.shape != b.shape
        or type(block) is not int
        or block < 1
        or type(family) is not int
        or family < 1
        or len(a) < 4 * block
    ):
        raise ValueError("Unmatched or insufficient blocks")
    d = a - b
    rng = np.random.default_rng(seed)
    starts = rng.integers(len(d), size=(4000, math.ceil(len(d) / block), 1))
    indexes = ((starts + np.arange(block)) % len(d)).reshape(len(starts), -1)[
        :, : len(d)
    ]
    means = d[indexes].mean(axis=1)
    return dict(
        delta=float(d.mean()),
        lower=float(np.quantile(means, 0.05 / family)),
        p_adjusted=min(
            1.0,
            float(
                family * (1 + np.sum(means - d.mean() >= d.mean())) / (1 + len(means))
            ),
        ),
        seed=seed,
        block=block,
        family=family,
    )


def warnings(metrics, policy, history, day):
    flags = []
    for name in ("forecast_loss", "brier", "turnover", "sharpe"):
        if name not in metrics:
            continue
        old, new = finite(metrics[name])
        if name == "sharpe" and (
            old <= 0 or metrics.get("meaningful_sharpe") is not True
        ):
            continue
        if name != "sharpe" and min(old, new) < 0:
            raise ValueError("Loss and turnover must be nonnegative")
        shift = (new - old) / max(abs(old), 1e-12)
        if (-shift if name == "sharpe" else shift) >= policy[name] - 1e-12:
            flags.append(name)
    if "volatility" in metrics:
        forecast, actual = finite(metrics["volatility"])
        low, high = policy["volatility_ratio"]
        if forecast <= 0 or actual < 0:
            raise ValueError("Expected positive forecast volatility")
        if not low <= actual / forecast <= high:
            flags.append("volatility")
    if "psi" in metrics:
        psi = finite([metrics["psi"]])[0]
        if psi >= policy["psi_warning"]:
            flags.append("psi")
    if any(h["day"] >= day for h in history) or [h["day"] for h in history] != sorted(
        set(h["day"] for h in history)
    ):
        raise ValueError("Review dates must increase")
    emitted = []
    for k in flags:
        count = policy["persistence"] - 1
        repeat = count == 0 or (
            len(history) >= count and all(k in h["flags"] for h in history[-count:])
        )
        recent = any(
            k in h["emitted"] and (day - h["day"]).days < policy["cooldown_days"]
            for h in history
        )
        if repeat and not recent:
            emitted.append(k)
    return dict(
        day=day,
        flags=flags,
        emitted=emitted,
        material=metrics.get("psi", 0) >= policy["psi_material"],
    )


def forecast_score(history, half_lives):
    """Equal-basket QLIKE over matched one-step origins using trailing observations."""
    x = finite(history, 2).mean(axis=1)
    if len(x) < 156:
        raise ValueError("Require 104 prior plus 52 evaluation weeks")
    scores = {}
    for half in [None, *half_lives]:
        losses = []
        for i in range(len(x) - 52, len(x)):
            fit = x[i - 104 : i]
            w, _, cov, n = moments(fit[:, None], half)
            h = float(cov[0, 0])
            if h <= 0:
                raise ValueError("Nonpositive forecast variance")
            innovation = x[i] - fit.mean()
            losses.append(math.log(h) + innovation**2 / h)
        scores[str(half) if half else "equal"] = dict(
            qlike=float(np.mean(losses)), effective_n=n, losses=losses
        )
    for k, r in scores.items():
        if k != "equal":
            r["paired"] = paired(
                -np.array(r["losses"]),
                -np.array(scores["equal"]["losses"]),
                family=len(half_lives),
            )
    return scores


def variance_scale_review(history):
    """Retrospective loss diagnostic only. No fitted scale is applied to an account."""
    x = finite(history, 2).mean(axis=1)
    if len(x) != 156:
        raise ValueError("Require 156 observations")
    ratios = []
    rows = []
    for i in range(104, 156):
        fit = x[i - 104 : i]
        forecast = float(fit.var(ddof=1))
        if forecast <= 0:
            raise ValueError("Positive variance required")
        observed = float((x[i] - fit.mean()) ** 2)
        if len(ratios) >= 26:
            # 26 prior residuals with 26 units of regularisation toward scale one.
            scale = float((26 + sum(ratios[-26:])) / 52)
            revised = forecast * scale
            rows.append(
                dict(
                    index=i,
                    scale=scale,
                    reference=forecast,
                    challenger=revised,
                    innovation_squared=observed,
                    reference_loss=math.log(forecast) + observed / forecast,
                    challenger_loss=math.log(revised) + observed / revised,
                )
            )
        ratios.append(observed / forecast)
    test = paired(
        [-r["challenger_loss"] for r in rows],
        [-r["reference_loss"] for r in rows],
        block=4,
        family=5,
    )
    return dict(
        rows=rows, comparison=test, scope="REUSED_HISTORY_ONLY", activation=False
    )
