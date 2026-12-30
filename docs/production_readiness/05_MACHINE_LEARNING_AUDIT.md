# 05 — Machine Learning and AI Audit

Evidence: repository-wide `grep` for ML/LLM/RL libraries, inspection of `macro_alpha.py`,
`fourregimestrategies.py`, `live_strategy_training.py`, `macro_challenger_review.py`,
`portfolio_recession_model.py`, `model_diagnostics.py`, `model_lifecycle.py`,
`operational_model_review.py`, `scheduled_model_review.py`, `daily_alpha_training.py`.

---

## 1. What ML actually exists

| Model | Library | Where | Purpose |
|---|---|---|---|
| Multinomial logistic regression | `make_pipeline(StandardScaler(), LogisticRegression(C=settings["regularization_C"], max_iter=1000))` | `fourregimestrategies.py:65`, `macro_alpha.py:98`, `live_strategy_training.py:89` | Four-quadrant regime classification, 63-session-ahead forecast |
| Gaussian naive Bayes | `sklearn.naive_bayes.GaussianNB` | `macro_challenger_review.py:4` | Challenger benchmark for the regime model |
| Ridge logistic | `portfolio_recession_model.py:80` ("Recession logistic fit did not converge" guard) | `portfolio_recession_model.py` | Recession probability |
| Ledoit-Wolf shrinkage covariance | `LedoitWolf` (+ `OAS` in `completion_diagnostics.py`) | `covarianceengine.py`, `productallocation.py`, `smartregimeportfolio.py`, `hybridportfoliopolicy.py`, `diversifiedregimepolicy.py`, `institutionalportfolio.py`, `compare_portfolio_models.py`, `optimize_smart_portfolio.py` | Covariance estimation, not prediction |

**M-01:** there is **no deep learning and no reinforcement learning**. `grep` for
`torch|tensorflow|lightgbm|xgboost|reinforcement|q_learning|policy_gradient` returned nothing.
The mandate's RL sections therefore **do not apply** — and the project is better for it: no
complexity of that kind exists.

## 2. Training, validation and leakage controls

| Control | Evidence | Assessment |
|---|---|---|
| Chronological refit | `report_four_macro_strategies.py:209`: "Each training label is strictly observable before the decision close; monthly refits use at most 1,260 training examples after a 504-example minimum" | Sound: bounded window, monthly refit, label observability stated |
| Outcome embargo | `portfolio_recession_model.py:85` 24-month maturity embargo | Sound |
| Target honesty | "Economic states are rules derived from released conditions, not independently verified recession labels" (`:209`) | Honest: derived target, not observed NBER labels |
| Hyper-parameter search | None; `regularization_C` is a configured constant | **Good** — no search-induced overfitting |
| Calibration | `forecast_calibration.py`, `forecast_coverage.py`, `macro_forecast_store.py` | Present |
| Drift detection | `model_diagnostics.py:115 drift(reference, current)`, `:171 warnings(...)`, `:221 forecast_score(...)`, `:250 variance_scale_review(history)` | Present — genuine distribution-shift monitoring |
| Challenger comparison | `macro_challenger_review.py`, `shadow_challenger_experiment.py`, `stress_budget_challenger.py`, `model_diagnostics.py:138 paired()` | Present, with bootstrap + family adjustment |
| Promotion gating | `model_lifecycle.py:56 blockers()`, `:64 gate_failures()`, `:69 locked()`, `:76 history()`, `:98 record()`; `strategy_promotion.py` | Present; artefact carries `promotion_enabled=false` |
| Review cadence | `scheduled_model_review.py:156 tick(...)`, `operational_model_review.py:12 record(...)` | Exists, but `com.regime.p1-research` exits `78` at audit time |
| Model versioning | `model_lifecycle.record()` history; `research_id` + content digests in published JSON | Present |
| Reproducibility | Fixed seed `seed=20261230`; hash-addressed research datastore | Present |

## 3. Generative AI

**M-02 — no LLM is used anywhere in the platform.** A repository-wide search for
`openai|anthropic|claude|gpt-|llm|langchain|huggingface|transformers` matched only `re.fullmatch`
occurrences, not model clients. Narrative text in publications is therefore **template-driven
from computed values** (`sovereign_publications.py` `template()` `:45`, `prepare()` `:317`,
`render()` `:478`; `publication_design.py` ReportLab layout).

That is the strongest answer to the mandate's concern: the platform **cannot** invent financial
statistics, sources or market events in prose, because no generative model produces prose. The
residual risk is the opposite one — templated text must not over-state what the numbers support.
The `limitations` array attached to every published plan is the control for that, and it is
present.

## 4. Does the complexity earn its place?

| Model | Baseline comparison | Verdict |
|---|---|---|
| Logistic regime classifier | Compared against `GaussianNB` challenger and a no-forecast baseline | Appropriate: interpretable, monthly refit, bounded window |
| Ridge recession logistic | Two features (Treasury spread, unemployment change), expanding window with embargo | Appropriate: minimal, documented, low overfitting risk |
| Ledoit-Wolf covariance | Shrinkage vs sample covariance | Appropriate: standard fix for 32-asset covariance noise |
| Anything more complex | — | **Not present. Do not add it.** |

**M-03 (P2):** `model_review_report.py:140` notes "The 52 evaluation periods have been reused."
That is an honest admission that the historical window is exhausted for inferential purposes;
further model-selection evidence must come from the **forward cohort** (`forward_cohort.py`,
`prospective_strategy_ledger.py`), not from re-slicing history.

## 5. Verdict

The ML layer is **small, calibrated, leakage-aware and honestly labelled**, with drift
monitoring, challenger comparison and promotion gates that are currently closed. No unnecessary
complexity exists. The gaps are operational rather than methodological: the scheduled model review
job is not running (`exit 78`), and promotion evidence must now come from prospective
observations because the historical evaluation periods have been reused.

