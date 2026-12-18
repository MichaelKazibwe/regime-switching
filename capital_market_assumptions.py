"""Research return components and general Black–Litterman views.

This module supplies a posterior diagnostic only. It never writes portfolio
weights, a forecast release or an approval.
"""

from datetime import datetime
import math

import numpy as np

from blacklitterman import BlackLittermanModel
from clientmandate import aware_time
from strategy_integrity import fingerprint

COMPONENTS = {
    "equity": ("earnings_yield", "growth", "valuation_change", "currency_return"),
    "bond": ("carry_yield", "roll_down", "duration_impact", "credit_loss_effect", "currency_return"),
    "cash": ("net_cash_yield", "currency_return"),
}


def planning_priors(entries, *, decision_time, base_currency):
    """Combine declared one-year arithmetic return components in fraction units."""
    cutoff=aware_time(decision_time)
    means={}
    unavailable={}
    for symbol,row in entries.items():
        fields=COMPONENTS.get(row.get("kind"),())
        if (not fields or row.get("unit")!="annual_arithmetic_fraction" or row.get("base_currency")!=base_currency
                or row.get("basis") not in {"SOURCED_PLANNING_PRIOR","REVIEWED_ESTIMATE"}
                or not row.get("source_id") or not row.get("available_at")):
            unavailable[symbol]="COMPONENT_CONTRACT_UNAVAILABLE"
            continue
        if aware_time(row["available_at"])>cutoff:
            unavailable[symbol]="FUTURE_COMPONENT_EVIDENCE"
            continue
        values=row.get("components",{})
        if set(values)!=set(fields) or any(type(v) not in (int,float) or not math.isfinite(v) for v in values.values()):
            unavailable[symbol]="REQUIRED_COMPONENTS_UNAVAILABLE"
            continue
        means[symbol]=sum(values.values())
    return dict(status="RESEARCH_PLANNING_PRIORS",annual_nominal_returns=means,unavailable=unavailable,
                base_currency=base_currency,decision_time=cutoff.isoformat(),input_id=fingerprint(entries),
                execution_enabled=False,promotion_enabled=False)


def research_posterior(prior, covariance, *, tau, decision_time: datetime, views=None):
    """Use a stable view-space solve and retain the prior without reviewed views.

    All inputs are real-number annual arithmetic fractions in one common
    reporting currency. A correlated Omega is supported.
    """
    prior,covariance=np.asarray(prior,float),np.asarray(covariance,float)
    if (prior.ndim!=1 or not prior.size or covariance.shape!=(prior.size,prior.size)
            or not np.isfinite(prior).all() or not np.isfinite(covariance).all()
            or not np.allclose(covariance,covariance.T,rtol=0.,atol=1e-12)
            or np.min(np.linalg.eigvalsh(covariance))<-1e-12
            or type(tau) not in (int,float) or not math.isfinite(tau) or tau<=0):
        raise ValueError("Finite prior, symmetric PSD covariance and positive tau required")
    cutoff=aware_time(decision_time)
    if (views is None or views.get("status")!="REVIEWED_RESEARCH_VIEWS" or not views.get("review_evidence_id")
            or not views.get("available_at") or aware_time(views["available_at"])>cutoff):
        return dict(status="PRIOR_WITHOUT_QUALIFIED_VIEWS",posterior=prior.copy(),
                    execution_enabled=False,promotion_enabled=False)
    p,q,omega=(np.asarray(views[key],float) for key in ("P","Q","Omega"))
    if (q.ndim!=1 or not q.size or p.shape!=(q.size,prior.size) or omega.shape!=(q.size,q.size)
            or not all(np.isfinite(a).all() for a in (p,q,omega))
            or not np.allclose(omega,omega.T,rtol=0.,atol=1e-12) or np.min(np.linalg.eigvalsh(omega))<=0):
        raise ValueError("Compatible view exposures and positive-definite correlated view error required")
    uncertainty=tau*covariance
    view_covariance=p@uncertainty@p.T+omega
    innovation=q-p@prior
    adjustment=BlackLittermanModel._solve(view_covariance,innovation)
    if not np.allclose(view_covariance@adjustment,innovation,rtol=1e-8,atol=1e-12):
        raise ValueError("Black–Litterman view solve failed residual reconciliation")
    return dict(status="SHADOW_POSTERIOR",posterior=prior+uncertainty@p.T@adjustment,
                review_evidence_id=views["review_evidence_id"],execution_enabled=False,promotion_enabled=False)
