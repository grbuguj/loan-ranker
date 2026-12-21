"""테스트에서 같이 쓰는 기본 고객과 상품. 필요한 칸만 replace()로 바꿔 쓴다."""

from loan_ranker.core.models import (
    CreditBand,
    Customer,
    ExistingPaymentBand,
    IncomeBand,
    JobType,
    Product,
    Purpose,
    Repayment,
)

CUSTOMER = Customer(
    purpose=Purpose.LIVING,
    purpose_note=None,
    amount=10_000_000,
    term_months=36,
    repayment=Repayment.EQUAL_PAYMENT,
    job_type=JobType.EMPLOYEE,
    income_band=IncomeBand.FROM_30M_TO_50M,
    existing_payment_band=ExistingPaymentBand.LT_500K,
    credit_band=CreditBand.FROM_701_TO_800,
    salary_transfer=True,
)

PRODUCT = Product(
    product_id="TEST_001_1",
    company_name="테스트은행",
    product_name="테스트신용대출",
    rates_by_band={
        CreditBand.GT_900: 5.0,
        CreditBand.FROM_801_TO_900: 6.0,
        CreditBand.FROM_701_TO_800: 7.4,
        CreditBand.LE_700: None,
    },
    rate_avg=6.0,
    purposes=frozenset({Purpose.LIVING, Purpose.REFINANCE}),
    max_amount=30_000_000,
    terms_months=frozenset({12, 36}),
    repayments=frozenset({Repayment.EQUAL_PAYMENT}),
    eligible_jobs=frozenset({JobType.EMPLOYEE}),
)
