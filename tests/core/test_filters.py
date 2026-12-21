from dataclasses import replace

from loan_ranker.core.filters import (
    check_amount,
    check_eligibility,
    check_purpose,
    check_rate_available,
    check_repayment,
    check_term,
)
from loan_ranker.core.models import CreditBand, JobType, Purpose, Repayment, RuleStatus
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
