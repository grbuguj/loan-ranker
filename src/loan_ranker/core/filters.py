"""고객이 받을 수 있는 상품인지 규칙별로 판정한다."""

from loan_ranker.core.models import Customer, Product, RuleResult, RuleStatus


def check_purpose(customer: Customer, product: Product) -> RuleResult:
    """고객의 대출 목적을 상품이 허용하는지 본다."""
    if customer.purpose in product.purposes:
        return RuleResult("purpose", RuleStatus.PASS)
    return RuleResult(
        "purpose",
        RuleStatus.EXCLUDE,
        f"{customer.purpose.value} 목적은 지원하지 않는 상품입니다",
    )


def check_term(customer: Customer, product: Product) -> RuleResult:
    """고객이 원하는 대출 기간을 상품이 허용하는지 본다."""
    if customer.term_months in product.terms_months:
        return RuleResult("term", RuleStatus.PASS)
    return RuleResult(
        "term",
        RuleStatus.EXCLUDE,
        f"{customer.term_months}개월 기간은 지원하지 않는 상품입니다",
    )


def check_repayment(customer: Customer, product: Product) -> RuleResult:
    """고객이 고른 상환방식을 상품이 허용하는지 본다."""
    if customer.repayment in product.repayments:
        return RuleResult("repayment", RuleStatus.PASS)
    return RuleResult(
        "repayment",
        RuleStatus.EXCLUDE,
        f"{customer.repayment.value} 상환방식은 지원하지 않는 상품입니다",
    )


def check_eligibility(customer: Customer, product: Product) -> RuleResult:
    """고객의 직업이 상품 가입 대상인지 본다."""
    if customer.job_type in product.eligible_jobs:
        return RuleResult("eligibility", RuleStatus.PASS)
    return RuleResult(
        "eligibility",
        RuleStatus.EXCLUDE,
        f"{customer.job_type.value}은(는) 이 상품의 가입 대상이 아닙니다",
    )


def check_amount(customer: Customer, product: Product) -> RuleResult:
    """희망 금액이 상품 한도 이하인지 본다. 한도와 같은 금액은 통과다."""
    if customer.amount <= product.max_amount:
        return RuleResult("amount", RuleStatus.PASS)
    return RuleResult(
        "amount",
        RuleStatus.EXCLUDE,
        f"희망 금액 {customer.amount:,}원이 상품 한도 {product.max_amount:,}원을 넘습니다",
    )


def check_rate_available(customer: Customer, product: Product) -> RuleResult:
    """고객의 신용점수 구간에 공시 금리가 있는지 본다."""
    if product.rates_by_band[customer.credit_band] is not None:
        return RuleResult("rate_available", RuleStatus.PASS)
    return RuleResult(
        "rate_available",
        RuleStatus.EXCLUDE,
        f"{customer.credit_band.value} 구간은 이 상품의 금리 정보가 없습니다",
    )
