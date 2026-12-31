"""The invented studies that compare three baselines (A26)."""
import numpy as np
import pandas as pd
import pytest

from src import baseline_simulation as bs
from src import stage1_model as model


def rng(seed=1):
    return np.random.default_rng(seed)


def test_places_and_worlds():
    assert bs.N == 467 and sorted({f[:2] for f in bs.FIPS}) == ["01", "13", "37", "45", "47"] and (np.diag(bs.NEAR) == 0).all()
    size, share = bs.world(0)
    assert share.sum() == pytest.approx(1) and (share > 0).all() and (size > 0).all() and 300 < np.median(size) < 1500
    assert (bs.world(0)[1] == share).all() and (bs.world(1)[1] != share).all()


def test_ways_in_which_all_counties_change_together():
    training = slice(bs.START, bs.START + 36)
    even, steps = bs.expected("even", rng()), bs.expected("steps", rng())
    assert len(even) == 52 and even[training].sum() == pytest.approx(600, rel=0.01) and even[12] / even[8] == pytest.approx(np.exp(0.03))
    first = steps[0]
    assert (steps / first).round(6).tolist() == [1.0] * 34 + [1.5] * 10 + [1.9] * 4 + [1.5] * 4     # 2021Q3 is the 35th quarter
    draws = np.log([bs.expected("random", rng(i)) / even for i in range(400)])
    assert abs(draws.mean()) < 0.03 and draws.std() == pytest.approx(0.3, abs=0.03)
    assert np.corrcoef(draws[:, 20], draws[:, 21])[0, 1] == pytest.approx(0.9, abs=0.04)


@pytest.mark.parametrize("spread", list(bs.SPREADS))
def test_petitions(monkeypatch, spread):
    """The means of each quarter: no spread before 2015, none at all without spread, and more petitions near many recent ones with it."""
    means, real = [], model.draw
    monkeypatch.setattr(model, "draw", lambda r, mean, dispersion: means.append(mean) or real(r, mean, dispersion))
    total, (_, share) = bs.expected("even", rng()), bs.world(0)
    y = bs.petitions(spread, total, share, rng())
    factor = np.stack(means, axis=1) / (total * share[:, None])
    assert y.shape == (467, 52) and factor[:, :bs.START] == pytest.approx(1)
    if spread == "none":
        assert factor == pytest.approx(1)
        return
    if spread == "shares":
        assert np.sum(means, axis=1) == pytest.approx(total)
    for t in (10, 30, 51):
        near = model.product(bs.NEAR, y[:, t - 4:t].sum(axis=1))
        order = np.argsort(near)
        assert (np.diff(factor[order, t]) >= -1e-12).all() and factor[order[-1], t] > 1.5 * factor[order[0], t]


def test_one_study(monkeypatch):
    found = bs.study(("factor", "even", 0))
    assert len(found) == len(bs.BASELINES) and all(len(row) == len(bs.RESULTS) + 1 for row in found)
    assert found == bs.study(("factor", "even", 0)) and all(row[-1] == 0 for row in found)
    real = model.fit
    monkeypatch.setattr(model, "fit", lambda *a: (*real(*a)[:2], False))
    assert all(row == [False] * 4 + [14] for row in bs.study(("factor", "even", 0)))      # two models, six origins and the holdout


def test_table(monkeypatch, capsys, tmp_path):
    class Here:
        """Pool without other processes."""
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def map(self, function, jobs, chunksize):
            return [function(j) for j in jobs]

    def study(job):
        spread, level, i = job
        return [[i < 1, i < 2, i < 3, spread == "none", 0], [level == "random"] * 4 + [0], [False] * 4 + [i]]
    monkeypatch.setattr(bs, "study", study)
    monkeypatch.setattr(bs, "get_context", lambda kind: type("Context", (), {"Pool": Here}))
    bs.main("4", tmp_path / "single.csv")
    blocks = capsys.readouterr().out.split("\n\n")
    assert blocks[0].startswith("Invented studies: 4 for each of 4 kinds of spread times 3 ways") and len(blocks) == 1 + 3 + 12
    assert [b.split("\n")[0] for b in blocks[1:5]] == ["No spread, all (12 studies)", "No spread, all counties change together at random (4 studies)",
                                                      "Spread, all (36 studies)", "  none / even (4 studies)"]
    values = lambda block: [line[28:].split() for line in block.strip("\n").split("\n")[2:]]
    assert values(blocks[1]) == [["25.0%", "50.0%", "75.0%", "100.0%", "0"], ["33.3%"] * 4 + ["0"], ["0.0%"] * 4 + ["18"]]
    assert values(blocks[2])[1] == ["100.0%"] * 4 + ["0"] and values(blocks[3])[0] == ["25.0%", "50.0%", "75.0%", "0.0%", "0"]
    single = pd.read_csv(tmp_path / "single.csv")
    assert len(single) == 4 * 4 * 3 * 3 and single[single.baseline == "counts"].holdout.sum() == 12
