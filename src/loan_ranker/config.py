from loan_ranker.core.models import ExistingPaymentBand, IncomeBand

# 넘으면 경고 (제외는 안 함)
AFFORDABILITY_WARN_RATIO = 0.40

# 구간별 연소득 대표값(원). 낮은 쪽으로 잡음
INCOME_REPRESENTATIVE: dict[IncomeBand, int] = {
    IncomeBand.LT_30M: 24_000_000,
    IncomeBand.FROM_30M_TO_50M: 30_000_000,
    IncomeBand.GE_50M: 50_000_000,
}

# 기존 대출 월 상환액 대표값(원)
EXISTING_PAYMENT_REPRESENTATIVE: dict[ExistingPaymentBand, int] = {
    ExistingPaymentBand.NONE: 0,
    ExistingPaymentBand.LT_500K: 500_000,
    ExistingPaymentBand.GE_500K: 1_000_000,
}

MAX_LOAN_AMOUNT = 100_000_000  # 데모 기준
ALLOWED_TERMS_MONTHS = frozenset({12, 24, 36, 60})
