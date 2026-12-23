"""통과·경고 상품을 예상 금리 순으로 줄 세우고, 제외 상품은 따로 모은다."""

from collections.abc import Iterable

from loan_ranker.core.filters import evaluate_filters
from loan_ranker.core.models import (
    Customer,
    FilterResult,
    PricedProduct,
    Product,
    RankedItem,
    RuleStatus,
)
from loan_ranker.core.pricing import price_product


def rank_products(
    customer: Customer, products: list[Product]
) -> tuple[list[RankedItem], list[RankedItem]]:
    """(순위가 매겨진 상품, 제외된 상품) 두 목록을 돌려준다."""
    candidates: list[tuple[Product, FilterResult, PricedProduct]] = []
    excluded: list[RankedItem] = []

    for product in products:
        result = evaluate_filters(customer, product)
        if result.status is RuleStatus.EXCLUDE:
            excluded.append(RankedItem(rank=None, product=product, filter=result, priced=None))
        else:
            candidates.append((product, result, price_product(customer, product)))

    # 예상 금리 오름차순, 같으면 상품명 순
    candidates.sort(key=lambda c: (c[2].expected_rate, c[0].product_name))
    ranked = [
        RankedItem(rank=i, product=product, filter=result, priced=priced)
        for i, (product, result, priced) in enumerate(candidates, start=1)
    ]
    excluded.sort(key=lambda item: item.product.product_name)
    return ranked, excluded


def lowest_rate(product: Product) -> float | None:
    """모든 신용점수 구간 중 가장 낮은 공시 금리. 금리가 하나도 없으면 None."""
    return min((r for r in product.rates_by_band.values() if r is not None), default=None)


def sort_by_lowest_rate(items: Iterable[RankedItem]) -> list[tuple[RankedItem, float]]:
    """광고처럼 최저금리만 보고 줄 세운다. 내 금리순과 비교해 보여 주는 용도다."""
    pairs = [(item, rate) for item in items if (rate := lowest_rate(item.product)) is not None]
    return sorted(pairs, key=lambda pair: (pair[1], pair[0].product.product_name))
