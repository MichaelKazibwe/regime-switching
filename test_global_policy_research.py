from decimal import Decimal

import pytest

from global_policy_research import research


def config():
    return {
        'schema_version': 1, 'currency': 'USD', 'frequency': 'weekly', 'units': 'decimal_fraction',
        'probability_total': '0.9999', 'probabilities': {'one': '0.4999', 'two': '0.5000'},
        'regime_allocations': {'one': {'equity': '0.65', 'cash': '0.35'},
                               'two': {'equity': '0.65', 'cash': '0.35'}},
        'stress_cases': {'equity_crash': {'equity': '-0.40', 'cash': '0'}},
    }


def test_normalization_and_signed_stress():
    result = research(config())
    assert sum(map(Decimal, result['blend_decimal'].values())) == 1
    assert Decimal(result['stress_results']['equity_crash']['portfolio_return_decimal']) == Decimal('-.26')
    assert result['execution_enabled'] is result['promotion_enabled'] is False
    assert Decimal('.5406') * Decimal('.04') == Decimal('.021624')
    assert Decimal('1.15') * Decimal('.9') - 1 == Decimal('.035')


def test_rejects_bad_regime_and_missing_shock():
    submitted = config()
    submitted['regime_allocations']['two']['cash'] = '0.30'
    with pytest.raises(ValueError, match='declared total'):
        research(submitted)
    submitted = config()
    del submitted['stress_cases']['equity_crash']['cash']
    with pytest.raises(ValueError, match='including zeros'):
        research(submitted)


def test_rejects_ambiguous_units_and_probability_total():
    submitted = config()
    submitted['probability_total'] = '1'
    with pytest.raises(ValueError, match='declared total'):
        research(submitted)
    submitted = config()
    submitted['probabilities']['one'] = .4999
    with pytest.raises(ValueError, match='decimal fraction string'):
        research(submitted)


def test_four_regime_reference_arithmetic():
    # Arithmetic fixture only. These values are never loaded into policy configuration.
    submitted = config()
    submitted['probabilities'] = dict(zip(('DG', 'IG', 'ST', 'DS'),
                                          ('0.3255', '0.4043', '0.0692', '0.2009'), strict=True))
    names = ('equity', 'government', 'inflation_linked', 'gold', 'commodities', 'futures', 'cash')
    columns = ((75, 10, 5, 3, 2, 3, 2), (60, 5, 10, 7, 10, 5, 3),
               (30, 5, 20, 15, 15, 10, 5), (30, 40, 5, 10, 0, 5, 10))
    submitted['regime_allocations'] = {
        regime: {asset: str(Decimal(value) / 100) for asset, value in zip(names, column, strict=True)}
        for regime, column in zip(submitted['probabilities'], columns, strict=True)
    }
    submitted['stress_cases'] = {}
    blend = research(submitted)['blend_decimal']
    assert abs(sum(map(Decimal, blend.values())) - 1) < Decimal('1e-10')
    assert abs(Decimal(blend['equity']) * 100 - Decimal('56.779178')) < Decimal('0.000001')
    assert abs(Decimal(blend['futures']) * 100 - Decimal('4.6949695')) < Decimal('0.00000001')
