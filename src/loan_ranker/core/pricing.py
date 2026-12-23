from loan_ranker.core.models import Customer, PricedProduct, Product, Repayment


def calc_payment(
    amount: int, annual_rate: float, term_months: int, repayment: Repayment
) -> tuple[int, int]:
    """(월 상환액, 총이자). 만기일시면 월 이자를 월 상환액으로 봄"""
    if amount <= 0:
        raise ValueError("금액은 0보다 커야 합니다")
    if term_months <= 0:
        raise ValueError("기간은 0보다 커야 합니다")
    if annual_rate < 0:
        raise ValueError("금리는 0과 같거나 커야 합니다")

    # 월 이율
    r = annual_rate / 100 / 12

    if repayment is Repayment.BULLET:
        interest = r * amount
        return round(interest), round(interest * term_months)

    # 원리금균등
    if r == 0:
        monthly = amount / term_months

    else:
        top = amount * r
        bottom = 1 - (1 + r) ** (-term_months)
        monthly = top / bottom

    return round(monthly), round(monthly * term_months - amount)


def price_product(customer: Customer, product: Product) -> PricedProduct:
    rate = product.rates_by_band[customer.credit_band]
    if rate is None:
        raise ValueError("금리가 없는 상품은 계산할 수 없습니다")
    monthly, total = calc_payment(customer.amount, rate, customer.term_months, customer.repayment)
    return PricedProduct(
        product_id=product.product_id,
        expected_rate=rate,
        monthly_payment=monthly,
        total_interest=total,
    )
