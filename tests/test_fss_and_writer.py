from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from loan_ranker.ai.writer import explain_items, summarize, template_explanation, tidy_purpose
from loan_ranker.core.models import Purpose, RankedItem, RateSource, Repayment, TextSource
from loan_ranker.core.ranker import rank_products
from loan_ranker.sources.fss_api import FssApiError, fetch_credit_loan_rows
from loan_ranker.sources.repository import get_products, save_cache
from tests.core.samples import CUSTOMER, PRODUCT
from tests.test_repository import BASE_GENERAL, BASE_MINUS, RATE_GENERAL

PAGE_1 = {"result": {"err_cd": "000", "max_page_no": 2, "baseList": [{"a": 1}], "optionList": []}}
PAGE_2 = {"result": {"err_cd": "000", "max_page_no": 2, "baseList": [{"a": 2}], "optionList": []}}


def test_fetch_follows_all_pages() -> None:
    seen_pages: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = request.url.params["pageNo"]
        seen_pages.append(page)
        assert request.url.params["auth"] == "KEY"
        return httpx.Response(200, json=PAGE_1 if page == "1" else PAGE_2)

    base, options = fetch_credit_loan_rows("KEY", transport=httpx.MockTransport(handler))

    assert seen_pages == ["1", "2"]
    assert base == [{"a": 1}, {"a": 2}]
    assert options == []


def test_fetch_raises_on_api_error_code() -> None:
    bad = {"result": {"err_cd": "999", "err_msg": "인증 실패", "max_page_no": 1}}

    with pytest.raises(FssApiError, match="인증 실패"):
        fetch_credit_loan_rows(
            "KEY", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=bad))
        )


def _make_cache(tmp_path: Path) -> tuple[Path, Path]:
    """테스트용 임시 캐시와 overlay를 만든다. 실제 data 폴더에는 손대지 않는다."""
    cache = tmp_path / "cache.json"
    save_cache(cache, [{**BASE_GENERAL, "dcls_month": "202611"}, BASE_MINUS], [RATE_GENERAL])
    overlay = tmp_path / "overlay.json"
    overlay.write_text(
        '{"default": {"purposes": ["LIVING"], "max_amount": 30000000, '
        '"terms_months": [12, 36], "repayments": ["EQUAL_PAYMENT"], '
        '"eligible_jobs": ["EMPLOYEE"]}, "products": {}}',
        encoding="utf-8",
    )
    return cache, overlay


def test_get_products_falls_back_to_cache_on_network_error(tmp_path: Path) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    cache, overlay = _make_cache(tmp_path)
    products, month, source = get_products(
        cache, overlay, api_key="KEY", transport=httpx.MockTransport(fail)
    )

    assert source is RateSource.CACHE
    assert month == "202611"
    assert [p.product_id for p in products] == ["0010001_CR0001A_1"]


def test_get_products_falls_back_to_cache_on_api_error_code(tmp_path: Path) -> None:
    def error(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"result": {"err_cd": "010", "err_msg": "인증키 오류"}})

    cache, overlay = _make_cache(tmp_path)
    _, _, source = get_products(cache, overlay, api_key="KEY", transport=httpx.MockTransport(error))

    assert source is RateSource.CACHE


def test_get_products_without_key_uses_cache(tmp_path: Path) -> None:
    cache, overlay = _make_cache(tmp_path)

    _, _, source = get_products(cache, overlay, None)

    assert source is RateSource.CACHE


def test_live_success_saves_cache_and_reports_live(tmp_path: Path) -> None:
    cache, overlay = _make_cache(tmp_path)
    live_result = {
        "err_cd": "000",
        "max_page_no": 1,
        "baseList": [{**BASE_GENERAL, "dcls_month": "202612"}],
        "optionList": [RATE_GENERAL],
    }

    def ok(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"result": live_result})

    products, month, source = get_products(
        cache, overlay, api_key="KEY", transport=httpx.MockTransport(ok)
    )

    assert source is RateSource.LIVE
    assert month == "202612"
    assert len(products) == 1
    assert cache.exists()


def _ranked_item() -> RankedItem:
    ranked, _ = rank_products(CUSTOMER, [PRODUCT])
    return ranked[0]


def test_template_explanation_states_facts() -> None:
    item = _ranked_item()
    text = template_explanation(item, CUSTOMER, best=item)

    assert "7.40%" in text
    assert "가장 낮아요" in text


def test_template_explanation_compares_with_first() -> None:
    dearer = replace(
        PRODUCT, product_id="P2", rates_by_band={band: 8.4 for band in PRODUCT.rates_by_band}
    )
    ranked, _ = rank_products(CUSTOMER, [dearer, PRODUCT])

    text = template_explanation(ranked[1], CUSTOMER, best=ranked[0])

    assert "1.00%p 높아" in text


def _reply(text: str, stop_reason: str = "end_turn") -> httpx.MockTransport:
    body = {"stop_reason": stop_reason, "content": [{"type": "text", "text": text}]}
    return httpx.MockTransport(lambda request: httpx.Response(200, json=body))


@pytest.mark.parametrize(
    "text",
    [
        "좋은 상품이에요.",  # 금리가 빠짐
        "금리가 7.40%이고 한도는 9,999만원이에요.",  # 없는 숫자를 지어냄
        "금리 7.40%로 추천해요.",  # 권유
    ],
)
def test_unsafe_ai_text_is_rejected(text: str) -> None:
    out = explain_items((_ranked_item(),), CUSTOMER, llm_key="K", transport=_reply(text))

    assert out[0].explanation_source is TextSource.TEMPLATE


def test_cut_off_ai_text_is_rejected() -> None:
    out = explain_items(
        (_ranked_item(),), CUSTOMER, llm_key="K", transport=_reply("금리 7.40%로", "max_tokens")
    )

    assert out[0].explanation_source is TextSource.TEMPLATE


def test_other_purpose_is_tidied_or_kept() -> None:
    customer = replace(CUSTOMER, purpose=Purpose.OTHER, purpose_note="결혼식 잔금")

    assert tidy_purpose(CUSTOMER) == CUSTOMER.purpose.value
    assert tidy_purpose(customer) == "기타(결혼식 잔금)"
    assert tidy_purpose(customer, "K", _reply("결혼 자금")) == "기타(결혼 자금)"
    assert tidy_purpose(customer, "K", _reply("설명이 " * 20)) == "기타(결혼식 잔금)"


def test_summary_uses_ai_text_only_with_known_numbers() -> None:
    ranked, excluded = rank_products(CUSTOMER, [PRODUCT])

    good, source = summarize(CUSTOMER, ranked, excluded, "K", _reply("부담이 크지 않아요."))
    assert (good, source) == ("부담이 크지 않아요.", TextSource.AI)

    text, source = summarize(CUSTOMER, ranked, excluded, "K", _reply("부담은 99%예요."))
    assert source is TextSource.TEMPLATE
    assert "310,603원" in text


def test_ai_text_with_numbers_is_accepted() -> None:
    text = "내 구간 금리가 7.40%로 가장 낮아요."
    out = explain_items((_ranked_item(),), CUSTOMER, llm_key="K", transport=_reply(text))

    assert out[0].explanation_source is TextSource.AI
    assert out[0].explanation == text


def test_network_failure_keeps_template() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    out = explain_items(
        (_ranked_item(),), CUSTOMER, llm_key="K", transport=httpx.MockTransport(fail)
    )

    assert out[0].explanation_source is TextSource.TEMPLATE


def test_bullet_summary_says_principal_is_left_out() -> None:
    customer = replace(CUSTOMER, repayment=Repayment.BULLET)
    product = replace(PRODUCT, repayments=frozenset({Repayment.BULLET}))
    ranked, excluded = rank_products(customer, [product])

    text, _ = summarize(customer, ranked, excluded)

    assert "만기 원금을 뺀 상환 부담" in text

    # AI가 이 말을 빼먹으면 쓰지 않는다
    _, source = summarize(customer, ranked, excluded, "K", _reply("부담이 낮은 편이에요."))
    assert source is TextSource.TEMPLATE


def test_summary_explains_when_nothing_matches() -> None:
    ranked, excluded = rank_products(CUSTOMER, [replace(PRODUCT, purposes=frozenset())])

    text, _ = summarize(CUSTOMER, ranked, excluded)

    assert "맞는 상품이 없어요" in text


def test_only_top_items_call_ai() -> None:
    products = [replace(PRODUCT, product_id=f"P{n}", product_name=f"상품{n}") for n in range(5)]
    ranked, _ = rank_products(CUSTOMER, products)

    out = explain_items(ranked, CUSTOMER, llm_key="K", transport=_reply("금리는 7.40%예요."))

    assert [item.explanation_source for item in out] == [TextSource.AI] * 3 + [
        TextSource.TEMPLATE
    ] * 2
