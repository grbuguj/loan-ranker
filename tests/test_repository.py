import json
from pathlib import Path

from loan_ranker.core.models import CreditBand, JobType, Purpose, Repayment
from loan_ranker.sources.repository import parse_products

OVERLAY = {
    "default": {
        "purposes": ["LIVING"],
        "max_amount": 30_000_000,
        "terms_months": [12, 36],
        "repayments": ["EQUAL_PAYMENT"],
        "eligible_jobs": ["EMPLOYEE"],
    },
    "products": {},
}

BASE_GENERAL = {
    "fin_co_no": "0010001",
    "fin_prdt_cd": "CR0001A",
    "crdt_prdt_type": "1",
    "kor_co_nm": "테스트은행",
    "fin_prdt_nm": "신용대출",
}
BASE_MINUS = {**BASE_GENERAL, "fin_prdt_cd": "CR0001C", "crdt_prdt_type": "2"}
BASE_NO_RATE = {**BASE_GENERAL, "fin_prdt_cd": "NR0001"}

RATE_GENERAL = {
    "fin_co_no": "0010001",
    "fin_prdt_cd": "CR0001A",
    "crdt_prdt_type": "1",
    "crdt_lend_rate_type": "A",
    "crdt_grad_1": 4.65,
    "crdt_grad_4": 6.82,
    "crdt_grad_5": 7.2,
    "crdt_grad_6": None,
    "crdt_grad_avg": 4.99,
}
RATE_BASE_ROW = {**RATE_GENERAL, "crdt_lend_rate_type": "B"}  # 기준금리 행은 무시해야 함


def test_only_general_credit_products_are_kept() -> None:
    products = parse_products([BASE_GENERAL, BASE_MINUS], [RATE_GENERAL], OVERLAY)

    assert [p.product_id for p in products] == ["0010001_CR0001A_1"]


def test_rates_come_from_lending_rate_row_by_band() -> None:
    product = parse_products([BASE_GENERAL], [RATE_BASE_ROW, RATE_GENERAL], OVERLAY)[0]

    assert product.rates_by_band[CreditBand.GT_900] == 4.65
    assert product.rates_by_band[CreditBand.FROM_701_TO_800] == 7.2
    assert product.rates_by_band[CreditBand.LE_700] is None
    assert product.rate_avg == 4.99


def test_product_without_rate_row_has_no_rates() -> None:
    product = parse_products([BASE_NO_RATE], [RATE_GENERAL], OVERLAY)[0]

    assert all(rate is None for rate in product.rates_by_band.values())
    assert product.rate_avg is None


def test_overlay_fills_rule_fields() -> None:
    product = parse_products([BASE_GENERAL], [RATE_GENERAL], OVERLAY)[0]

    assert product.purposes == frozenset({Purpose.LIVING})
    assert product.max_amount == 30_000_000
    assert product.terms_months == frozenset({12, 36})
    assert product.repayments == frozenset({Repayment.EQUAL_PAYMENT})
    assert product.eligible_jobs == frozenset({JobType.EMPLOYEE})


def test_product_specific_overlay_overrides_default() -> None:
    overlay = {**OVERLAY, "products": {"0010001_CR0001A_1": {"max_amount": 50_000_000}}}

    product = parse_products([BASE_GENERAL], [RATE_GENERAL], overlay)[0]

    assert product.max_amount == 50_000_000
    assert product.terms_months == frozenset({12, 36})


def test_real_overlay_file_is_valid_for_every_product() -> None:
    """오타(없는 목적 이름 등)가 있으면 여기서 바로 실패한다."""
    path = Path(__file__).parent.parent / "data" / "overlay.json"
    overlay = json.loads(path.read_text(encoding="utf-8"))
    base_rows = []
    for product_id in overlay["products"]:
        company, code, kind = product_id.split("_")
        base_rows.append(
            {**BASE_GENERAL, "fin_co_no": company, "fin_prdt_cd": code, "crdt_prdt_type": kind}
        )

    products = parse_products(base_rows, [], overlay)

    assert len(products) == 18
