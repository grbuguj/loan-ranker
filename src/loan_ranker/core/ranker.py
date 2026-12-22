"""통과·경고 상품을 예상 금리 순으로 줄 세우고, 제외 상품은 따로 모은다."""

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
