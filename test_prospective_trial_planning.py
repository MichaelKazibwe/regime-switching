"""Exact binomial checks on illustrative trial-design alternatives."""

import pytest

from prospective_trial_planning import exact_power


def test_twelve_block_gate_has_low_power_under_an_eighty_percent_alternative():
    result = exact_power(12, .80)
    assert result["minimum_wins"] == 11
    assert result["null_probability"] == pytest.approx(13/4096)
    assert result["power"] == pytest.approx(12*.80**11*.20+.80**12)
    assert exact_power(24, .80)["power"] >= .8


def test_small_block_count_cannot_clear_adjusted_hurdle():
    result = exact_power(6, .9)
    assert result["minimum_wins"] is None
    assert result["power"] == 0.
