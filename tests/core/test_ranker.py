from dataclasses import replace

from loan_ranker.core.models import CreditBand, Product, RuleStatus
from loan_ranker.core.ranker import rank_products, sort_by_lowest_rate
from tests.core.samples import CUSTOMER, PRODUCT


def make_product(name: str, rate: float) -> Product:
    """이름과 701~800점 금리만 다른 상품을 만든다."""
    return replace(
        PRODUCT,
        product_id=f"P_{name}",
        product_name=name,
        rates_by_band={**PRODUCT.rates_by_band, CreditBand.FROM_701_TO_800: rate},
    )


def test_ranks_by_expected_rate_ascending() -> None:
    products = [make_product("나", 7.0), make_product("가", 6.0)]

    ranked, _ = rank_products(CUSTOMER, products)

    assert [item.product.product_name for item in ranked] == ["가", "나"]
    assert [item.rank for item in ranked] == [1, 2]


def test_same_rate_is_ordered_by_name() -> None:
    products = [make_product("나", 6.0), make_product("가", 6.0)]

    ranked, _ = rank_products(CUSTOMER, products)

    assert [item.product.product_name for item in ranked] == ["가", "나"]


def test_excluded_products_have_no_rank_and_no_price() -> None:
    blocked = replace(make_product("다", 5.0), purposes=frozenset())
    products = [make_product("가", 6.0), blocked]

    ranked, excluded = rank_products(CUSTOMER, products)

    assert [item.product.product_name for item in ranked] == ["가"]
    assert len(excluded) == 1
    assert excluded[0].rank is None
    assert excluded[0].priced is None
    assert excluded[0].filter.status is RuleStatus.EXCLUDE


def test_ranked_items_carry_price_and_filter() -> None:
    ranked, _ = rank_products(CUSTOMER, [make_product("가", 7.2)])

    item = ranked[0]
    assert item.priced is not None
    assert item.priced.expected_rate == 7.2
    assert item.priced.monthly_payment == 309_686
    assert item.filter.product_id == "P_가"


def test_lowest_rate_order_can_differ_from_my_order() -> None:
    ad_rates = {**PRODUCT.rates_by_band, CreditBand.GT_900: 3.0, CreditBand.FROM_701_TO_800: 9.0}
    ad = replace(make_product("광고", 9.0), rates_by_band=ad_rates)
    no_rate = replace(
        make_product("없음", 6.0), rates_by_band={band: None for band in PRODUCT.rates_by_band}
    )

    ranked, excluded = rank_products(CUSTOMER, [ad, make_product("내것", 7.0), no_rate])
    by_lowest = sort_by_lowest_rate([*ranked, *excluded])

    assert [item.product.product_name for item in ranked] == ["내것", "광고"]
    assert [(item.product.product_name, rate) for item, rate in by_lowest] == [
        ("광고", 3.0),
        ("내것", 5.0),
    ]
