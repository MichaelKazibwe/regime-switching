from datetime import datetime, timezone
import json

import pytest

from uganda_fx import calculate_fx, quote_status

NOW = datetime(2026, 12, 18, 19, tzinfo=timezone.utc)


@pytest.fixture
def rate_file(tmp_path):
    path = tmp_path / "rates.json"
    path.write_text(json.dumps({
        "schema_version": 1, "pair": "UGX_PER_USD",
        "status": "APPROVED_FOR_PRIVATE_INDICATIVE_DISPLAY", "source": "Synthetic QA",
        "rights_reference": "QA-only", "approved_by": "QA fixture", "freshness_hours": 24,
        "quotes": [
            {"date": "2026-12-17", "observed_at": "2026-12-17T14:00:00+03:00",
             "received_at": "2026-12-17T14:05:00+03:00", "rate": "3750"},
            {"date": "2026-12-18", "observed_at": "2026-12-18T14:00:00+03:00",
             "received_at": "2026-12-18T14:05:00+03:00", "rate": "3450"},
        ],
    }))
    return path


def test_manual_converts_both_directions_with_currency_precision():
    request = dict(mode="manual", currency="UGX", amount="3750000", rate="3750")
    result = calculate_fx(request, None, now=NOW)
    assert result["original_amount"] == "3750000"
    assert result["estimated_amount"] == "1000.00"
    assert result["quote"]["kind"] == "ENTERED_ASSUMPTION"
    assert result["settled_amount"] is None and not result["execution_enabled"]
    reverse = calculate_fx(dict(request, currency="USD", amount="1000.01"), None, now=NOW)
    assert reverse["estimated_currency"] == "UGX" and reverse["estimated_amount"] == "3750038"
    for rate in ("-1", "0", "NaN", "1e9"):
        with pytest.raises(ValueError):
            calculate_fx(dict(request, rate=rate), None, now=NOW)


def test_latest_rate_pins_identity_and_stale_rate_blocks_new_estimates(rate_file):
    quote = quote_status(rate_file, NOW)["quote"]
    args = dict(mode="latest", currency="USD", amount="1", quote_id=quote["quote_id"])
    assert calculate_fx(args, rate_file, now=NOW)["estimated_amount"] == "3450"
    with pytest.raises(ValueError, match="rate changed"):
        calculate_fx(dict(args, quote_id="old"), rate_file, now=NOW)
    later = NOW.replace(day=20)
    assert quote_status(rate_file, later)["status"] == "STALE"
    with pytest.raises(ValueError, match="current approved"):
        calculate_fx(args, rate_file, now=later)
    archived = calculate_fx(dict(mode="historical", currency="USD", amount="1", date="2026-12-17"),
                            rate_file, now=later)
    assert archived["estimated_amount"] == "3750"
    with pytest.raises(ValueError, match="no approved observation"):
        calculate_fx(dict(mode="historical", currency="USD", amount="1", date="2026-12-19"),
                     rate_file, now=later)


def test_stress_and_historical_translation_use_same_fx_for_benchmark(rate_file):
    returns = dict(portfolio_return="5", benchmark_return="0")
    stress = calculate_fx(dict(mode="stress", fx_change="-8", liability="3750000", rate="3750", **returns),
                          rate_file, now=NOW)
    assert stress["portfolio_ugx_return_pct"] == "-3.4000"
    assert stress["benchmark_ugx_return_pct"] == "-8.0000"
    assert stress["liability_usd_at_start"] == "1000.00"
    assert stress["liability_usd_under_stress"] == "1086.96"
    historical = calculate_fx(dict(mode="historical_returns", start_date="2026-12-17",
                                   end_date="2026-12-18", **returns), rate_file, now=NOW)
    assert historical["portfolio_ugx_return_pct"] == stress["portfolio_ugx_return_pct"]
    assert historical["opening_quote"]["quote_id"] != historical["ending_quote"]["quote_id"]


def test_duplicate_future_and_unapproved_quotes_fail_closed(rate_file):
    original = json.loads(rate_file.read_text())
    duplicate = {**original, "quotes": original["quotes"] * 2}
    future = {**original, "quotes": [{**original["quotes"][0], "received_at": "2026-12-19T14:00:00+03:00"}]}
    unapproved = {**original, "status": "PENDING"}
    for invalid in (duplicate, future, unapproved):
        rate_file.write_text(json.dumps(invalid))
        assert quote_status(rate_file, NOW) == {"status": "UNAVAILABLE", "quote": None}
