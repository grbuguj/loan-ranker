"""순위 항목마다 설명 문장을 만든다. 템플릿이 기본이고, LLM은 문장만 다듬는다.

원칙: 결정은 코드가 하고, 문장은 코드가 준 사실만 쓴다.
다듬은 문장에 금리·월 상환액이 빠지면 템플릿으로 되돌린다.
"""

from __future__ import annotations

from dataclasses import replace

import httpx

from loan_ranker.ai.client import ask_llm
from loan_ranker.core.models import Customer, RankedItem, RuleStatus, TextSource


def _facts(item: RankedItem, customer: Customer) -> dict[str, str]:
    assert item.priced is not None  # 순위 항목에는 항상 가격이 있다
    warn = next((r.reason for r in item.filter.rules if r.status is RuleStatus.WARN), None)
    return {
        "company": item.product.company_name,
        "product": item.product.product_name,
        "band": customer.credit_band.value,
        "rate": f"{item.priced.expected_rate:.2f}%",
        "monthly": f"{item.priced.monthly_payment:,}원",
        "total": f"{item.priced.total_interest:,}원",
        "warning": warn or "",
    }


def template_explanation(item: RankedItem, customer: Customer) -> str:
    """사실만 이어 붙인 기본 문장."""
    f = _facts(item, customer)
    text = (
        f"{f['band']} 구간 공시 금리는 {f['rate']}예요. "
        f"월 상환액은 약 {f['monthly']}, 총이자는 약 {f['total']}이에요."
    )
    if f["warning"]:
        text += f" 참고: {f['warning']}."
    return text


def _polish_prompt(facts: dict[str, str]) -> str:
    lines = "\n".join(f"- {k}: {v}" for k, v in facts.items() if v)
    return (
        "아래 사실만 사용해서 대출 상품 설명을 한국어 2문장으로 쓰세요. "
        "사실에 없는 금리, 금액, 혜택은 절대 쓰지 마세요.\n"
        f"{lines}"
    )


def explain_items(
    items: tuple[RankedItem, ...] | list[RankedItem],
    customer: Customer,
    llm_key: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> tuple[RankedItem, ...]:
    """각 항목에 설명 문장을 붙여서 돌려준다. llm_key가 없으면 전부 템플릿."""
    result: list[RankedItem] = []
    for item in items:
        facts = _facts(item, customer)
        text, source = template_explanation(item, customer), TextSource.TEMPLATE
        if llm_key:
            try:
                polished = ask_llm(_polish_prompt(facts), llm_key, transport=transport)
                # 숫자 검사: 금리와 월 상환액이 문장에 그대로 있어야 채택
                if polished and facts["rate"] in polished and facts["monthly"] in polished:
                    text, source = polished, TextSource.AI
            except (httpx.HTTPError, KeyError, ValueError):
                pass  # 템플릿 문장을 그대로 쓴다
        result.append(replace(item, explanation=text, explanation_source=source))
    return tuple(result)
