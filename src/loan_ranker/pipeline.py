"""검증 → 필터 → 금리·정렬 → AI 문장 → 결과 묶기. 순서는 AI를 부르기 전에 이미 정해진다."""

from concurrent.futures import ThreadPoolExecutor

import httpx

from loan_ranker.ai.writer import explain_items, summarize, tidy_purpose
from loan_ranker.core.models import (
    Customer,
    PipelineResult,
    Product,
    RateSource,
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
    # 세 가지 문장은 서로 기다릴 필요가 없어 동시에 만든다
    with ThreadPoolExecutor() as pool:
        purpose_job = pool.submit(tidy_purpose, customer, llm_key, transport)
        summary_job = pool.submit(summarize, customer, ranked, excluded, llm_key, transport)
        explained = explain_items(ranked, customer, llm_key=llm_key, transport=transport)
        summary, summary_source = summary_job.result()
        purpose_label = purpose_job.result()
    return PipelineResult(
        summary=summary,
        summary_source=summary_source,
        purpose_label=purpose_label,
        items=explained,
        excluded=tuple(excluded),
        rate_source=rate_source,
        rate_base_month=rate_base_month,
    )
