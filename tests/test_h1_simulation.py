"""The invented studies behind A27."""
import numpy as np
import pytest

from src import h1_simulation as h


@pytest.mark.parametrize("spread", h.SPREADS)
def test_petitions_have_the_expected_total(spread):
    share = h.base.world(0)[1]
    y = sum(h.petitions(spread, share, np.random.default_rng([1, i])).sum(axis=(0, 1)) for i in range(12)) / 12
    expected = h.base.expected("even", None)
    assert y[h.base.START:].sum() == pytest.approx(expected[h.base.START:].sum(), rel=0.05)


def test_a_study_is_reproducible_and_all_fits_converge():
    first = h.study(("none", 3))
    assert first == h.study(("none", 3)) and len(first) == len(h.WAYS)
    assert all(0 < p <= 1 and not failed for p, _, failed in first)
