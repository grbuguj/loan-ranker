from dataclasses import replace

from loan_ranker.core.models import Purpose
from loan_ranker.core.validate import validate_customer
from tests.core.samples import CUSTOMER


def test_valid_customer_has_no_errors() -> None:
    assert validate_customer(CUSTOMER) == []


def test_zero_amount_is_rejected() -> None:
    errors = validate_customer(replace(CUSTOMER, amount=0))

    assert len(errors) == 1
    assert "0원보다" in errors[0]


def test_amount_over_limit_is_rejected() -> None:
    errors = validate_customer(replace(CUSTOMER, amount=100_000_001))

    assert len(errors) == 1
    assert "100,000,000" in errors[0]


def test_unsupported_term_is_rejected() -> None:
    errors = validate_customer(replace(CUSTOMER, term_months=48))

    assert len(errors) == 1
    assert "기간" in errors[0]


def test_other_purpose_needs_note() -> None:
    customer = replace(CUSTOMER, purpose=Purpose.OTHER, purpose_note="   ")

    errors = validate_customer(customer)

    assert len(errors) == 1
    assert "목적" in errors[0]


def test_other_purpose_with_note_is_valid() -> None:
    customer = replace(CUSTOMER, purpose=Purpose.OTHER, purpose_note="사업 운영비")

    assert validate_customer(customer) == []
