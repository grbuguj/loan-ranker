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
    """(순위, 제외)"""
    candidates: list[tuple[Product, FilterResult, PricedProduct]] = []
    excluded: list[RankedItem] = []

    for product in products:
        result = evaluate_filters(customer, product)
        if result.status is RuleStatus.EXCLUDE:
            excluded.append(RankedItem(rank=None, product=product, filter=result, priced=None))
        else:
            candidates.append((product, result, price_product(customer, product)))

    # 금리가 같으면 상품명 순
    candidates.sort(key=lambda c: (c[2].expected_rate, c[0].product_name))
    ranked = [
        RankedItem(rank=i, product=product, filter=result, priced=priced)
        for i, (product, result, priced) in enumerate(candidates, start=1)
    ]
    excluded.sort(key=lambda item: item.product.product_name)
    return ranked, excluded


def lowest_rate(product: Product) -> float | None:
    return min((r for r in product.rates_by_band.values() if r is not None), default=None)


def sort_by_lowest_rate(items: Iterable[RankedItem]) -> list[tuple[RankedItem, float]]:
    pairs = [(item, rate) for item in items if (rate := lowest_rate(item.product)) is not None]
    return sorted(pairs, key=lambda pair: (pair[1], pair[0].product.product_name))
