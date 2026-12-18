import pytest

from loan_ranker.core.models import Repayment
from loan_ranker.core.pricing import calc_payment


@pytest.mark.parametrize(
    ("amount", "rate", "months", "repayment", "expected"),
    [
        (10_000_000, 7.4, 36, Repayment.EQUAL_PAYMENT, (310_603, 1_181_712)),
        (10_000_000, 7.2, 36, Repayment.EQUAL_PAYMENT, (309_686, 1_148_704)),
        (20_000_000, 5.86, 60, Repayment.EQUAL_PAYMENT, (385_355, 3_121_324)),
        (10_000_000, 7.4, 36, Repayment.BULLET, (61_667, 2_220_000)),
        (5_000_000, 0.0, 12, Repayment.EQUAL_PAYMENT, (416_667, 0)),
        (4_800_000, 0.0, 24, Repayment.EQUAL_PAYMENT, (200_000, 0)),
    ],
)
def test_calc_payment(
    amount: int, rate: float, months: int, repayment: Repayment, expected: tuple[int, int]
) -> None:
    assert calc_payment(amount, rate, months, repayment) == expected


@pytest.mark.parametrize(
    ("amount", "rate", "months"),
    [
        (0, 7.4, 36),
        (-1, 7.4, 36),
        (10_000_000, 7.4, 0),
        (10_000_000, -1.0, 36),
    ],
)
def test_calc_payment_rejects_invalid_input(amount: int, rate: float, months: int) -> None:
    with pytest.raises(ValueError, match=r"금액|기간|금리"):
        calc_payment(amount, rate, months, Repayment.EQUAL_PAYMENT)
