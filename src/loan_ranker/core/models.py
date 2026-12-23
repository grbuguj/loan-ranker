"""금액은 원(int), 금리는 연 %(float)"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class Purpose(StrEnum):
    LIVING = "생활자금"
    REFINANCE = "대환"
    HOUSING = "전월세"
    OTHER = "기타"


class Repayment(StrEnum):
    EQUAL_PAYMENT = "원리금균등"
    BULLET = "만기일시"


class JobType(StrEnum):
    EMPLOYEE = "직장인"
    SELF_EMPLOYED = "자영업"
    OTHER = "무직·기타"


class IncomeBand(StrEnum):
    LT_30M = "3천만 원 미만"
    FROM_30M_TO_50M = "3천~5천만 원"
    GE_50M = "5천만 원 이상"


class ExistingPaymentBand(StrEnum):
    NONE = "없음"
    LT_500K = "월 50만 원 미만"
    GE_500K = "월 50만 원 이상"


class CreditBand(StrEnum):
    GT_900 = "900점 초과"
    FROM_801_TO_900 = "801~900점"
    FROM_701_TO_800 = "701~800점"
    LE_700 = "700점 이하"


class RuleStatus(StrEnum):
    PASS = "통과"
    WARN = "경고"
    EXCLUDE = "제외"


class RateSource(StrEnum):
    LIVE = "실시간"
    CACHE = "저장본"


class TextSource(StrEnum):
    AI = "AI"
    TEMPLATE = "템플릿"


@dataclass(frozen=True, slots=True)
class Customer:
    purpose: Purpose
    purpose_note: str | None  # 기타일 때만
    amount: int  # 원
    term_months: int
    repayment: Repayment
    job_type: JobType
    income_band: IncomeBand
    existing_payment_band: ExistingPaymentBand
    credit_band: CreditBand
    salary_transfer: bool | None  # None = 미입력


@dataclass(frozen=True, slots=True)
class Preferential:
    """공시 평균에 이미 반영돼 있어서 금리 계산에는 안 씀"""

    key: str
    label: str
    max_discount_pp: float  # %p


@dataclass(frozen=True, slots=True)
class Product:
    product_id: str  # fin_co_no + fin_prdt_cd + crdt_prdt_type
    company_name: str
    product_name: str
    rates_by_band: Mapping[CreditBand, float | None]  # None = 취급 실적 없음
    rate_avg: float | None
    purposes: frozenset[Purpose]
    max_amount: int  # 원
    terms_months: frozenset[int]
    repayments: frozenset[Repayment]
    eligible_jobs: frozenset[JobType]
    preferentials: tuple[Preferential, ...] = ()


@dataclass(frozen=True, slots=True)
class RuleResult:
    rule_id: str
    status: RuleStatus
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class FilterResult:
    product_id: str
    status: RuleStatus
    rules: tuple[RuleResult, ...]


@dataclass(frozen=True, slots=True)
class PreferentialHint:
    label: str
    max_discount_pp: float
    met: bool | None


@dataclass(frozen=True, slots=True)
class PricedProduct:
    product_id: str
    expected_rate: float  # 연 %
    monthly_payment: int  # 원
    total_interest: int  # 원
    preferential_hints: tuple[PreferentialHint, ...] = ()


@dataclass(frozen=True, slots=True)
class RankedItem:
    """제외된 상품은 rank, priced가 None"""

    rank: int | None
    product: Product
    filter: FilterResult
    priced: PricedProduct | None
    explanation: str = ""
    explanation_source: TextSource = TextSource.TEMPLATE


@dataclass(frozen=True, slots=True)
class PipelineResult:
    summary: str
    summary_source: TextSource
    purpose_label: str
    items: tuple[RankedItem, ...]
    excluded: tuple[RankedItem, ...]
    rate_source: RateSource
    rate_base_month: str  # "202612"
