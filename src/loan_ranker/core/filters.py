"""고객이 받을 수 있는 상품인지 규칙별로 판정한다."""

from loan_ranker.config import (
    AFFORDABILITY_WARN_RATIO,
    EXISTING_PAYMENT_REPRESENTATIVE,
    INCOME_REPRESENTATIVE,
)
from loan_ranker.core.models import (
    Customer,
    FilterResult,
    Product,
    RuleResult,
    RuleStatus,
)
from loan_ranker.core.pricing import calc_payment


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


def affordability_ratio(customer: Customer, product: Product) -> float | None:
    """상환 부담 비율 = (기존 월 상환액 + 새 월 상환액) × 12 ÷ 연소득. 금리가 없으면 None."""
    rate = product.rates_by_band[customer.credit_band]
    if rate is None:
        return None
    new_monthly, _ = calc_payment(customer.amount, rate, customer.term_months, customer.repayment)
    existing_monthly = EXISTING_PAYMENT_REPRESENTATIVE[customer.existing_payment_band]
    return (existing_monthly + new_monthly) * 12 / INCOME_REPRESENTATIVE[customer.income_band]


def check_affordability(customer: Customer, product: Product) -> RuleResult:
    """상환 부담 비율이 기준을 넘으면 경고한다. 제외하지는 않는다.

    금리가 없으면 계산할 수 없으므로 통과로 둔다 (금리 규칙이 이미 제외한다).
    """
    ratio = affordability_ratio(customer, product)
    if ratio is None or ratio <= AFFORDABILITY_WARN_RATIO:
        return RuleResult("affordability", RuleStatus.PASS)
    return RuleResult(
        "affordability",
        RuleStatus.WARN,
        f"상환 부담 비율이 약 {ratio:.1%}로 기준 40%를 넘습니다",
    )


_SEVERITY = {RuleStatus.PASS: 0, RuleStatus.WARN: 1, RuleStatus.EXCLUDE: 2}


def evaluate_filters(customer: Customer, product: Product) -> FilterResult:
    """일곱 규칙을 모두 돌려 최종 판정을 낸다. 가장 나쁜 판정이 최종이다."""
    rules = (
        check_purpose(customer, product),
        check_term(customer, product),
        check_repayment(customer, product),
        check_eligibility(customer, product),
        check_amount(customer, product),
        check_rate_available(customer, product),
        check_affordability(customer, product),
    )
    status = max((r.status for r in rules), key=lambda s: _SEVERITY[s])
    return FilterResult(product_id=product.product_id, status=status, rules=rules)
