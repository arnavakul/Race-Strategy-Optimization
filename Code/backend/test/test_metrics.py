import pytest
from api.models.evaluation.metrics import mae, mape, r2, rmse


def test_regression_metrics_use_each_residual():
    actual = [1, 3]
    predicted = [2, 1]
    assert mae(actual, predicted) == pytest.approx(1.5)
    assert rmse(actual, predicted) == pytest.approx(2.5**0.5)
    assert mape(actual, predicted) == pytest.approx(83.3333333333)
    assert r2(actual, predicted) == pytest.approx(-1.5)


def test_metrics_reject_mismatched_or_empty_inputs():
    with pytest.raises(ValueError):
        mae([1], [1, 2])
    with pytest.raises(ValueError):
        rmse([], [])


def test_mape_ignores_zero_actual_rows():
    assert mape([0, 2], [10, 3]) == pytest.approx(50)
