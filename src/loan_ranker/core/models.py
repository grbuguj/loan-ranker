"""계층 사이에 주고받는 데이터 구조.

규칙
- 금액은 원 단위 int, 금리는 연 % 단위 float(예: 7.2는 연 7.2%).
- 모든 구조는 frozen: 한 번 만들면 바꾸지 않고, 바꿀 때는 새로 만든다.
- 이 파일은 다른 계층(ai, sources, app)을 import하지 않는다.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

# ── 선택지 (값 = 화면에 보이는 한국어) ─────────────────────────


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


# ── 입력 ─────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Customer:
    """검증을 통과한 고객 입력. 저장하지 않고 화면 세션에서만 쓴다."""

    purpose: Purpose
    purpose_note: str | None  # Purpose.OTHER일 때만 값이 있음
    amount: int  # 원
    term_months: int  # 12, 36, 60
    repayment: Repayment
    job_type: JobType
    income_band: IncomeBand
    existing_payment_band: ExistingPaymentBand
    credit_band: CreditBand
    salary_transfer: bool | None  # 선택 항목: None = 미입력


# ── 상품 ─────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Preferential:
    """우대조건. 금리 계산에는 쓰지 않고 '추가 인하 가능' 참고로만 표시한다."""

    key: str  # 판정 키. 현재는 "SALARY_TRANSFER"만 고객 입력과 연결
    label: str  # 화면 문구 (예: 급여이체)
    max_discount_pp: float  # 최대 인하 폭 (%p)


@dataclass(frozen=True, slots=True)
class Product:
    """공시 API 데이터와 overlay를 product_id로 합친 상품."""

    product_id: str  # fin_co_no_fin_prdt_cd_crdt_prdt_type
    company_name: str
    product_name: str
    rates_by_band: Mapping[CreditBand, float | None]  # None = 해당 구간 취급 실적 없음
    rate_avg: float | None
    purposes: frozenset[Purpose]
    max_amount: int  # 원
    terms_months: frozenset[int]
    repayments: frozenset[Repayment]
    eligible_jobs: frozenset[JobType]
    preferentials: tuple[Preferential, ...] = ()


# ── 결과 ─────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class RuleResult:
    """필터 규칙 하나의 판정."""

    rule_id: str
    status: RuleStatus
    reason: str | None = None  # PASS면 None


@dataclass(frozen=True, slots=True)
class FilterResult:
    """상품 하나에 대한 필터 전체 판정. status = 규칙 중 가장 나쁜 값."""

    product_id: str
    status: RuleStatus
    rules: tuple[RuleResult, ...]


@dataclass(frozen=True, slots=True)
class PreferentialHint:
    """우대조건 참고 표시. met = 충족 여부, None = 판단할 입력 없음."""

    label: str
    max_discount_pp: float
    met: bool | None


@dataclass(frozen=True, slots=True)
class PricedProduct:
    """예상 금리와 상환 금액 계산 결과."""

    product_id: str
    expected_rate: float  # 연 %
    monthly_payment: int  # 원
    total_interest: int  # 원
    preferential_hints: tuple[PreferentialHint, ...] = ()


@dataclass(frozen=True, slots=True)
class RankedItem:
    """화면에 보여줄 한 줄. 제외된 상품은 rank와 priced가 None."""

    rank: int | None
    product: Product
    filter: FilterResult
    priced: PricedProduct | None
    explanation: str = ""
    explanation_source: TextSource = TextSource.TEMPLATE


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """파이프라인 최종 결과."""

    summary: str
    summary_source: TextSource
    purpose_label: str  # 화면에 보일 목적. '기타'면 정리한 내용이 붙는다
    items: tuple[RankedItem, ...]  # 순위가 있는 상품 (통과 + 경고)
    excluded: tuple[RankedItem, ...]  # 제외된 상품과 사유
    rate_source: RateSource
    rate_base_month: str  # 공시 기준월, 예: "202611"
