"""설정값: 상환 부담 기준, 소득·기존 상환액 대표값."""

from loan_ranker.core.models import ExistingPaymentBand, IncomeBand

# 상환 부담 비율이 이 값을 넘으면 경고 (제외가 아니라 경고만 함)
AFFORDABILITY_WARN_RATIO = 0.40

# 소득 구간별 연소득 대표값 (원). 구간 안에서 가장 보수적인 값을 쓴다.
INCOME_REPRESENTATIVE: dict[IncomeBand, int] = {
    IncomeBand.LT_30M: 24_000_000,
    IncomeBand.FROM_30M_TO_50M: 30_000_000,
    IncomeBand.GE_50M: 50_000_000,
}

# 기존 대출 월 상환액 대표값 (원)
EXISTING_PAYMENT_REPRESENTATIVE: dict[ExistingPaymentBand, int] = {
    ExistingPaymentBand.NONE: 0,
    ExistingPaymentBand.LT_500K: 500_000,
    ExistingPaymentBand.GE_500K: 1_000_000,
}

# 입력 검사 기준
MAX_LOAN_AMOUNT = 100_000_000  # 희망 금액 상한 (원, 데모 기준)
ALLOWED_TERMS_MONTHS = frozenset({12, 24, 36, 60})
