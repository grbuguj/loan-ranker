from dataclasses import replace

from loan_ranker.core.filters import check_purpose
from loan_ranker.core.models import Purpose, RuleStatus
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
