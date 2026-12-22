"""Validate entered scenario weights and attribute shocks in offline research."""

import argparse
from decimal import Decimal, localcontext
from pathlib import Path
import re

from investment_policy import currency_code
from strategy_integrity import fingerprint, strict_json
from strategy_receipts import atomic_json


TOLERANCE = Decimal('1e-10')  # Fractional equivalent of 1e-8 percentage points.


def fraction(value, *, minimum=Decimal(0), maximum=Decimal(1)):
    if not isinstance(value, str) or not re.fullmatch(r'-?(0|[1-9][0-9]*)(\.[0-9]{1,24})?', value):
        raise ValueError('Enter an explicit decimal fraction string')
    parsed = Decimal(value)
    if not minimum <= parsed <= maximum:
        raise ValueError('Decimal fraction outside permitted range')
    return parsed


def weights(row, *, total=Decimal(1), keys=None):
    if not isinstance(row, dict) or not row or (keys is not None and set(row) != keys):
        raise ValueError('Complete, consistent asset or regime columns required')
    parsed = {key: fraction(value) for key, value in row.items()}
    if sum(parsed.values()) != total:
        raise ValueError('Weights do not sum to the declared total')
    return parsed


def research(config):
    fields = {'schema_version', 'currency', 'frequency', 'units', 'probability_total',
              'probabilities', 'regime_allocations', 'stress_cases'}
    if not isinstance(config, dict) or set(config) != fields or type(config['schema_version']) is not int or config['schema_version'] != 1:
        raise ValueError('Complete research schema version 1 required')
    currency_code(config['currency'])
    if config['units'] != 'decimal_fraction' or config['frequency'] not in ('daily', 'weekly', 'monthly', 'quarterly', 'annual'):
        raise ValueError('Explicit frequency and decimal fraction units required')
    with localcontext() as context:
        context.prec = 60
        total = fraction(config['probability_total'], minimum=Decimal('0.99'))
        probabilities = weights(config['probabilities'], total=total)
        rows = config['regime_allocations']
        if not isinstance(rows, dict) or rows.keys() != probabilities.keys():
            raise ValueError('Every regime must have one allocation')
        assets = None
        allocations = {}
        for name, row in rows.items():
            allocations[name] = weights(row, keys=assets)
            assets = set(allocations[name])
        blend = {asset: sum(probabilities[name] * allocations[name][asset] for name in rows) / total
                 for asset in sorted(assets)}
        if abs(sum(blend.values()) - 1) > TOLERANCE:
            raise ValueError('Normalized allocation does not reconcile')
        cases = config['stress_cases']
        if not isinstance(cases, dict):
            raise ValueError('Stress cases must be named complete asset shock vectors')
        results = {}
        for name, vector in cases.items():
            if not isinstance(vector, dict) or set(vector) != assets:
                raise ValueError('Specify every asset shock explicitly, including zeros')
            shocks = {key: fraction(value, minimum=Decimal(-1), maximum=Decimal('Infinity'))
                      for key, value in vector.items()}
            components = {key: blend[key] * shocks[key] for key in blend}
            results[name] = {'portfolio_return_decimal': str(sum(components.values())),
                             'asset_contribution_decimal': {key: str(value) for key, value in components.items()}}
        return {'schema_version': 1, 'status': 'ENTERED_SCENARIO_RESEARCH_ONLY',
                'execution_enabled': False, 'promotion_enabled': False, 'input_sha256': fingerprint(config),
                'inputs': config, 'blend_decimal': {key: str(value) for key, value in blend.items()},
                'stress_results': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    atomic_json(args.output, research(strict_json(args.config)), exclusive=True)
