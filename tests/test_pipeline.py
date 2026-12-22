from dataclasses import replace

import pytest

from loan_ranker.core.models import RateSource, RuleStatus, TextSource
from loan_ranker.pipeline import run_pipeline
from tests.core.samples import CUSTOMER, PRODUCT


def test_pipeline_ranks_passing_product() -> None:
    result = run_pipeline(CUSTOMER, [PRODUCT], rate_base_month="202611")

    assert len(result.items) == 1
    assert result.items[0].rank == 1
    assert result.excluded == ()
    assert result.rate_base_month == "202611"
    assert result.summary_source is TextSource.TEMPLATE
    assert result.rate_source is RateSource.CACHE


def test_pipeline_separates_excluded_products() -> None:
    blocked = replace(PRODUCT, product_id="BLOCK", purposes=frozenset())

    result = run_pipeline(CUSTOMER, [PRODUCT, blocked], rate_base_month="202611")

    assert len(result.items) == 1
    assert len(result.excluded) == 1
    assert result.excluded[0].filter.status is RuleStatus.EXCLUDE
    assert "1개" in result.summary


def test_pipeline_rejects_invalid_customer() -> None:
    with pytest.raises(ValueError, match="기간"):
        run_pipeline(replace(CUSTOMER, term_months=48), [PRODUCT], rate_base_month="202611")
