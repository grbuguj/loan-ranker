"""고객 입력이 계산 가능한 값인지 검사한다. 문제가 있으면 사유 목록을 돌려준다."""

from loan_ranker.config import ALLOWED_TERMS_MONTHS, MAX_LOAN_AMOUNT
from loan_ranker.core.models import Customer, Purpose


def validate_customer(customer: Customer) -> list[str]:
    """문제가 없으면 빈 목록, 있으면 사람이 읽을 사유 목록을 돌려준다."""
    errors: list[str] = []

    if customer.amount <= 0:
        errors.append("희망 금액은 0원보다 커야 합니다")
    elif customer.amount > MAX_LOAN_AMOUNT:
        errors.append(f"희망 금액은 {MAX_LOAN_AMOUNT:,}원 이하로 입력해 주세요")

    if customer.term_months not in ALLOWED_TERMS_MONTHS:
        errors.append("대출 기간은 12·24·36·60개월 중에서 골라 주세요")

    if customer.purpose is Purpose.OTHER and not (customer.purpose_note or "").strip():
        errors.append("목적이 '기타'이면 구체적인 목적을 적어 주세요")

    return errors
