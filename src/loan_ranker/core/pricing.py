"""예상 금리로 월 상환액과 총이자를 계산한다."""

from loan_ranker.core.models import Customer, PricedProduct, Product, Repayment


def calc_payment(
    amount: int, annual_rate: float, term_months: int, repayment: Repayment
) -> tuple[int, int]:
    """(월 상환액, 총이자)를 원 단위로 돌려준다.

    annual_rate는 연 % 단위다 (7.4 = 연 7.4%).
    만기일시의 월 상환액은 매달 내는 이자다.
    """
    # 금액·기간이 0 이하이거나 금리가 음수면 ValueError
    if amount <= 0:
        raise ValueError("금액은 0보다 커야 합니다")
    if term_months <= 0:
        raise ValueError("기간은 0보다 커야 합니다")
    if annual_rate < 0:
        raise ValueError("금리는 0과 같거나 커야 합니다")

    # 월 이율 r 구하기
    r = annual_rate / 100 / 12

    # 만기일시: 월 이자와 총이자
    if repayment is Repayment.BULLET:
        interest = r * amount
        return round(interest), round(interest * term_months)

    # 원리금균등: 금리가 0%일 때와 아닐 때
    if r == 0:
        monthly = amount / term_months

    else:
        top = amount * r
        bottom = 1 - (1 + r) ** (-term_months)
        monthly = top / bottom

    return round(monthly), round(monthly * term_months - amount)


def price_product(customer: Customer, product: Product) -> PricedProduct:
    """고객 신용 구간의 공시 금리로 상품 하나의 상환액을 계산한다.

    금리가 없는 상품은 호출하면 안 된다 (금리 규칙이 먼저 제외한다).
    """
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
