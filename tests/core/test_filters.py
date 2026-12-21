from dataclasses import replace

from loan_ranker.core.filters import (
    check_affordability,
    check_amount,
    check_eligibility,
    check_purpose,
    check_rate_available,
    check_repayment,
    check_term,
    evaluate_filters,
)
from loan_ranker.core.models import (
    CreditBand,
    IncomeBand,
    JobType,
    Purpose,
    Repayment,
    RuleStatus,
)
from tests.core.samples import CUSTOMER, PRODUCT


def test_purpose_passes_when_allowed() -> None:
    result = check_purpose(CUSTOMER, PRODUCT)

    assert result.rule_id == "purpose"
    assert result.status is RuleStatus.PASS
    assert result.reason is None


def test_purpose_excludes_when_not_allowed() -> None:
    customer = replace(CUSTOMER, purpose=Purpose.HOUSING)

    result = check_purpose(customer, PRODUCT)

    assert result.rule_id == "purpose"
    assert result.status is RuleStatus.EXCLUDE
    assert result.reason is not None
    assert "전월세" in result.reason


def test_term_passes_when_allowed() -> None:
    result = check_term(CUSTOMER, PRODUCT)

    assert result.rule_id == "term"
    assert result.status is RuleStatus.PASS


def test_term_excludes_when_not_allowed() -> None:
    customer = replace(CUSTOMER, term_months=60)

    result = check_term(customer, PRODUCT)

    assert result.rule_id == "term"
    assert result.status is RuleStatus.EXCLUDE
    assert result.reason is not None
    assert "60" in result.reason


def test_repayment_passes_when_allowed() -> None:
    result = check_repayment(CUSTOMER, PRODUCT)

    assert result.rule_id == "repayment"
    assert result.status is RuleStatus.PASS


def test_repayment_excludes_when_not_allowed() -> None:
    customer = replace(CUSTOMER, repayment=Repayment.BULLET)

    result = check_repayment(customer, PRODUCT)

    assert result.rule_id == "repayment"
    assert result.status is RuleStatus.EXCLUDE
    assert result.reason is not None
    assert "만기일시" in result.reason


def test_eligibility_passes_when_allowed() -> None:
    result = check_eligibility(CUSTOMER, PRODUCT)

    assert result.rule_id == "eligibility"
    assert result.status is RuleStatus.PASS


def test_eligibility_excludes_when_not_allowed() -> None:
    customer = replace(CUSTOMER, job_type=JobType.SELF_EMPLOYED)

    result = check_eligibility(customer, PRODUCT)

    assert result.status is RuleStatus.EXCLUDE
    assert result.reason is not None
    assert "자영업" in result.reason


def test_amount_passes_when_within_limit() -> None:
    result = check_amount(CUSTOMER, PRODUCT)

    assert result.rule_id == "amount"
    assert result.status is RuleStatus.PASS


def test_amount_passes_when_equal_to_limit() -> None:
    customer = replace(CUSTOMER, amount=PRODUCT.max_amount)

    result = check_amount(customer, PRODUCT)

    assert result.status is RuleStatus.PASS


def test_amount_excludes_when_over_limit() -> None:
    customer = replace(CUSTOMER, amount=40_000_000)

    result = check_amount(customer, PRODUCT)

    assert result.status is RuleStatus.EXCLUDE
    assert result.reason is not None
    assert "40,000,000" in result.reason


def test_rate_available_passes_when_rate_exists() -> None:
    result = check_rate_available(CUSTOMER, PRODUCT)

    assert result.rule_id == "rate_available"
    assert result.status is RuleStatus.PASS


def test_rate_available_excludes_when_rate_missing() -> None:
    customer = replace(CUSTOMER, credit_band=CreditBand.LE_700)

    result = check_rate_available(customer, PRODUCT)

    assert result.status is RuleStatus.EXCLUDE
    assert result.reason is not None
    assert "700점 이하" in result.reason


def test_affordability_passes_when_ratio_under_40_percent() -> None:
    # 기존 월 50만 + 새 월 약 31만, 연소득 3,000만 → 약 32%
    result = check_affordability(CUSTOMER, PRODUCT)

    assert result.rule_id == "affordability"
    assert result.status is RuleStatus.PASS


def test_affordability_warns_when_ratio_over_40_percent() -> None:
    # 같은 상환액에 연소득 2,400만 → 약 40.5%
    customer = replace(CUSTOMER, income_band=IncomeBand.LT_30M)

    result = check_affordability(customer, PRODUCT)

    assert result.status is RuleStatus.WARN
    assert result.reason is not None
    assert "40" in result.reason


def test_affordability_passes_when_rate_missing() -> None:
    # 금리가 없으면 계산할 수 없음 → 금리 규칙이 이미 제외하므로 여기선 통과로 둔다
    customer = replace(CUSTOMER, credit_band=CreditBand.LE_700)

    result = check_affordability(customer, PRODUCT)

    assert result.status is RuleStatus.PASS


def test_evaluate_passes_when_all_rules_pass() -> None:
    result = evaluate_filters(CUSTOMER, PRODUCT)

    assert result.product_id == PRODUCT.product_id
    assert result.status is RuleStatus.PASS
    assert len(result.rules) == 7


def test_evaluate_takes_worst_status_warn() -> None:
    customer = replace(CUSTOMER, income_band=IncomeBand.LT_30M)

    result = evaluate_filters(customer, PRODUCT)

    assert result.status is RuleStatus.WARN


def test_evaluate_exclude_beats_warn() -> None:
    customer = replace(CUSTOMER, income_band=IncomeBand.LT_30M, purpose=Purpose.HOUSING)

    result = evaluate_filters(customer, PRODUCT)

    assert result.status is RuleStatus.EXCLUDE
