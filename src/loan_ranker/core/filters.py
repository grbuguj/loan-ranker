"""고객이 받을 수 있는 상품인지 규칙별로 판정한다."""

from loan_ranker.core.models import Customer, Product, RuleResult, RuleStatus


def check_purpose(customer: Customer, product: Product) -> RuleResult:
    """고객의 대출 목적을 상품이 허용하는지 본다."""
    # TODO 1. 허용하면 통과, 아니면 사유와 함께 제외

    if customer.purpose in product.purposes:
        return RuleResult("purpose", RuleStatus.PASS)
    return RuleResult(
        "purpose",
        RuleStatus.EXCLUDE,
        f"{customer.purpose} 목적은 지원하지 않는 상품입니다",
    )
