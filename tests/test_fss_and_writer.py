from pathlib import Path

import httpx
import pytest

from loan_ranker.ai.writer import explain_items, template_explanation
from loan_ranker.core.models import RankedItem, RateSource, TextSource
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
    text = template_explanation(_ranked_item(), CUSTOMER)

    assert "7.40%" in text
    assert "310,603원" in text
    assert "1,181,712원" in text


def test_ai_text_without_numbers_falls_back_to_template() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"content": [{"type": "text", "text": "좋은 상품이에요."}]})

    out = explain_items(
        (_ranked_item(),), CUSTOMER, llm_key="K", transport=httpx.MockTransport(reply)
    )

    assert out[0].explanation_source is TextSource.TEMPLATE
    assert "7.40%" in out[0].explanation


def test_ai_text_with_numbers_is_accepted() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        text = "금리 7.40%, 월 310,603원으로 안내드려요."
        return httpx.Response(200, json={"content": [{"type": "text", "text": text}]})

    out = explain_items(
        (_ranked_item(),), CUSTOMER, llm_key="K", transport=httpx.MockTransport(reply)
    )

    assert out[0].explanation_source is TextSource.AI
    assert "310,603원" in out[0].explanation


def test_network_failure_keeps_template() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    out = explain_items(
        (_ranked_item(),), CUSTOMER, llm_key="K", transport=httpx.MockTransport(fail)
    )

    assert out[0].explanation_source is TextSource.TEMPLATE
