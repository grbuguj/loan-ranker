"""검증 → 필터 → 금리·정렬 → 결과 묶기. 화면과 AI 문장은 이 함수 바깥에서 붙인다."""

import httpx

from loan_ranker.ai.writer import explain_items
from loan_ranker.core.models import (
    Customer,
    PipelineResult,
    Product,
    RateSource,
    TextSource,
)
from loan_ranker.core.ranker import rank_products
from loan_ranker.core.validate import validate_customer


def run_pipeline(
    customer: Customer,
    products: list[Product],
    rate_base_month: str,
    rate_source: RateSource = RateSource.CACHE,
    llm_key: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> PipelineResult:
    """고객 한 명에 대해 상품 목록을 거르고 순위를 매긴 결과를 돌려준다.

    입력이 잘못됐으면 ValueError를 낸다. 화면은 이 함수를 부르기 전에 검사를 보여 주는 게 좋다.
    """
    errors = validate_customer(customer)
    if errors:
        raise ValueError("; ".join(errors))

    ranked, excluded = rank_products(customer, products)
    explained = explain_items(ranked, customer, llm_key=llm_key, transport=transport)
    summary = (
        f"조건에 맞는 상품 {len(ranked)}개를 예상 금리가 낮은 순서로 보여 드려요. "
        f"제외된 상품은 {len(excluded)}개예요."
    )
    return PipelineResult(
        summary=summary,
        summary_source=TextSource.TEMPLATE,
        items=explained,
        excluded=tuple(excluded),
        rate_source=rate_source,
        rate_base_month=rate_base_month,
    )
