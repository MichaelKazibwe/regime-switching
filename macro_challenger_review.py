"""Read-only scoring of frozen macro forecasts and retrospective challengers."""

import numpy as np
from sklearn.naive_bayes import GaussianNB

from forecast_calibration import nonoverlap_origins
from fourregimestrategies import FEATURES, quadrant
from strategy_integrity import fingerprint, strict_json


def scores(predictions):
    if not predictions:
        return {"outcomes": 0, "brier": None, "log_loss": None}
    p, y = zip(*predictions, strict=True)
    p = np.asarray(p)
    if (p.shape != (len(y),4) or not np.isfinite(p).all() or (p<0).any()
            or not np.allclose(p.sum(axis=1),1.,atol=1e-9,rtol=0.)):
        raise ValueError("Four normalized regime probabilities required")
    target = np.eye(4)[list(y)]
    return dict(outcomes=len(y),brier=float(np.square(p-target).sum(axis=1).mean()),
                log_loss=float(-np.log(np.clip(p[np.arange(len(y)),list(y)],1e-15,1.)).mean()))


def issued_review(root, features, *, label_sources, cutoff):
    """Score only sealed origins whose full horizon has elapsed."""
    import pandas as pd

    eligible = [row for row in features if row["date"] <= cutoff]
    index = {row["date"]:i for i,row in enumerate(eligible)}
    groups = {}
    seen = set()
    for path in sorted(root.glob("????-??-??-*.json")):
        record = strict_json(path)
        row = record["forecast"]
        key = (row["protocol_id"], row["market_session"])
        if (row["forecast_id"] != fingerprint({k:v for k,v in row.items() if k!="forecast_id"})
                or path.stem != f"{key[1]}-{key[0]}" or key in seen):
            raise ValueError("Invalid or duplicate macro receipt")
        seen.add(key)
        if row.get("synthetic_fixture") or pd.Timestamp(record["issued_at"]).date().isoformat()>cutoff:
            continue
        result = groups.setdefault(key[0],dict(pending=0,unscorable=0,model=[],frequency=[]))
        origin = index.get(key[1])
        horizon = row["prediction"]["settings"]["horizon_sessions"]
        if type(horizon) is not int or horizon<1:
            raise ValueError("Invalid forecast horizon")
        if origin is None or origin+horizon>=len(eligible):
            result["pending"]+=1
            continue
        endpoint = eligible[origin+horizon]
        prediction = row["prediction"]
        if (not endpoint.get("macro_valid") or prediction["probabilities"] is None
                or any(row["source_hashes"].get(k)!=h for k,h in label_sources.items())):
            result["unscorable"]+=1
            continue
        actual = quadrant(endpoint)
        result["model"].append((prediction["probabilities"],actual))
        result["frequency"].append((prediction["baseline"],actual))
    return {key:{**{k:group[k] for k in ("pending","unscorable")},
                 "model":scores(group["model"]),"frequency":scores(group["frequency"])}
            for key,group in groups.items()}


def historical_challengers(features, *, horizon=63, test_origins=16):
    """Frozen historical case study with aligned horizons and prior matured labels."""
    stop = len(features)-horizon
    start = stop-test_origins*horizon
    if start <= 2*horizon:
        return dict(status="INSUFFICIENT_HISTORY", evidence="RETROSPECTIVE_ONLY")
    training = [(row,features[i+horizon]) for i,row in enumerate(features[:start-horizon])
                if row.get("macro_valid") and features[i+horizon].get("macro_valid")]
    if not training:
        return dict(status="INSUFFICIENT_VALID_TRAINING", evidence="RETROSPECTIVE_ONLY")
    x = [[row[k] for k in FEATURES] for row,_ in training]
    y = [quadrant(end) for _,end in training]
    frequency = (np.bincount(y,minlength=4)+1)/(len(y)+4)
    model = GaussianNB()
    model.fit(x,y)
    arms = {"frequency":[],"persistence":[],"gaussian_naive_bayes":[]}
    examples=[]
    for i in nonoverlap_origins(features,start,stop,horizon):
        row,end = features[i],features[i+horizon]
        actual=quadrant(end)
        p = np.zeros(4)
        p[model.classes_] = model.predict_proba([[row[k] for k in FEATURES]])[0]
        persistence = np.eye(4)[quadrant(row)]
        for name,value in (("frequency",frequency),("persistence",.75*persistence+.25*frequency),
                           ("gaussian_naive_bayes",.75*p+.25*frequency)):
            arms[name].append((value,actual))
        examples.append({"origin":row["date"],"outcome":end["date"]})
    return dict(status="HISTORICAL_RESEARCH_ONLY", evidence="RETROSPECTIVE_ONLY", freeze=features[start]["date"],
                last_training_label=training[-1][1]["date"], horizons_overlap=False,
                scores={name:scores(predictions) for name,predictions in arms.items()}, windows=examples,
                calibrated_recession_probability=None, conditional_portfolio_loss=None, promotion_enabled=False)
