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
    errors = validate_customer(customer)
    if errors:
        raise ValueError("; ".join(errors))

    ranked, excluded = rank_products(customer, products)
    # 순위는 위에서 끝났고 여기부터는 문장만 만듦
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
