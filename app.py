"""휴대폰 앱처럼 쓰는 Streamlit 화면. 실행: uv run python -m streamlit run app.py

입력 화면과 결과 화면을 오간다. PC에서 열어도 가운데에 휴대폰 크기로 보인다.
"""

import os
from enum import Enum
from html import escape
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from loan_ranker.core.models import (
    CreditBand,
    Customer,
    ExistingPaymentBand,
    IncomeBand,
    JobType,
    PipelineResult,
    Purpose,
    RankedItem,
    RateSource,
    Repayment,
    RuleStatus,
    TextSource,
)
from loan_ranker.core.validate import validate_customer
from loan_ranker.pipeline import run_pipeline
from loan_ranker.sources.repository import get_products

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
CACHE_PATH = ROOT / "data" / "cache" / "raw_fss_20261217.json"
OVERLAY_PATH = ROOT / "data" / "overlay.json"
WON_PER_MAN = 10_000

# 화면을 오가도 유지할 입력값과 기본값
DEFAULTS: dict[str, object] = {
    "amount_man": 1_000,
    "purpose": Purpose.LIVING,
    "purpose_note": "",
    "term": 36,
    "repayment": Repayment.EQUAL_PAYMENT,
    "job": JobType.EMPLOYEE,
    "income": IncomeBand.FROM_30M_TO_50M,
    "existing": ExistingPaymentBand.NONE,
    "credit": CreditBand.FROM_801_TO_900,
}

MAX_AMOUNT_MAN = 10_000
AMOUNT_CHIPS = [100, 500, 1_000]

# 공시의 정식 이름이 길거나 낯선 은행은 흔히 부르는 이름으로 보여 준다
SHORT_NAMES = {"한국스탠다드차타드은행": "SC제일은행", "중소기업은행": "기업은행"}


def enum_select[E: Enum](label: str, enum_cls: type[E], key: str) -> E:
    """Enum 값을 한글 라벨로 고르게 하는 선택 상자. 글자 입력은 막아 키보드가 안 뜨게 한다."""
    return st.selectbox(
        label, list(enum_cls), format_func=lambda e: e.value, key=key, filter_mode=None
    )


def bank_name(item: RankedItem) -> str:
    name = item.product.company_name.replace("주식회사", "").strip()
    return escape(SHORT_NAMES.get(name, name))


def app_bar(title: str, step: int) -> str:
    """상단 바와 진행 막대. 고객정보 확인(1) → 조건 입력(2) → 상품 비교(3) → 신청(4)."""
    return (
        f'<div class="bar">{title}<span><b>{step}</b> / 4</span></div>'
        f'<div class="track"><i style="width:{step * 25}%"></i></div>'
    )


def key_value(label: str, value: str, extra: str = "") -> str:
    return f'<div class="kv {extra}"><span>{label}</span><b class="num">{value}</b></div>'


def item_row(item: RankedItem, amount: int, repayment: Repayment) -> str:
    """순위 한 줄. 누르면 상환 내역이 펼쳐진다."""
    assert item.priced is not None  # 순위 항목은 항상 가격이 있다
    monthly, interest = item.priced.monthly_payment, item.priced.total_interest
    is_bullet = repayment is Repayment.BULLET
    monthly_label = "월 이자" if is_bullet else "월 상환액"
    warnings = [
        escape(r.reason) for r in item.filter.rules if r.status is RuleStatus.WARN and r.reason
    ]
    tag = '<span class="tag">상환 부담</span>' if warnings else ""

    detail = key_value(monthly_label, f"{monthly:,}원")
    if is_bullet:
        detail += key_value("만기에 갚을 원금", f"{amount:,}원")
    detail += key_value("총이자", f"{interest:,}원")
    detail += key_value("총 상환금액", f"{amount + interest:,}원", "sum")
    detail += "".join(f'<div class="caution">{w}</div>' for w in warnings)
    # 템플릿 문장은 위 표와 내용이 같으므로, AI가 쓴 설명일 때만 덧붙인다
    if item.explanation_source is TextSource.AI:
        detail += f'<div class="note">{escape(item.explanation)}</div>'

    name = bank_name(item)
    product = escape(
        "".join(item.product.product_name.splitlines())
    )  # 공시 원문에 줄바꿈이 섞여 있다
    return (
        f'<details class="item {"first" if item.rank == 1 else ""}"><summary>'
        f'<span class="no num">{item.rank}</span><span class="logo">{name[0]}</span>'
        f'<div><div class="bank">{name}{tag}</div>'
        f'<div class="prod">{product}</div></div>'
        f'<div class="right num"><div class="rate">연 {item.priced.expected_rate:.2f}%</div>'
        f'<div class="pay">월 {monthly:,}원</div></div>'
        f'<span class="chev"></span></summary><div class="detail">{detail}</div></details>'
    )


def excluded_row(item: RankedItem) -> str:
    """제외된 상품과 사유."""
    reasons = "<br>".join(
        escape(r.reason) for r in item.filter.rules if r.status is RuleStatus.EXCLUDE and r.reason
    )
    name = bank_name(item)
    return (
        f'<div class="out"><span class="logo">{name[0]}</span>'
        f'<div><div class="bank">{name}</div><div class="why">{reasons}</div></div></div>'
    )


def add_amount(man: int) -> None:
    """금액 버튼을 누르면 더한다. 상한을 넘지 않는다."""
    current = int(st.session_state.amount_man or 0)
    st.session_state.amount_man = min(current + man, MAX_AMOUNT_MAN)


def read_customer() -> Customer:
    """화면에 입력된 값을 고객 양식으로 옮긴다."""
    s = st.session_state
    return Customer(
        purpose=s.purpose,
        purpose_note=s.purpose_note or None,
        amount=int(s.amount_man or 0) * WON_PER_MAN,
        term_months=s.term,
        repayment=s.repayment,
        job_type=s.job,
        income_band=s.income,
        existing_payment_band=s.existing,
        credit_band=s.credit,
        salary_transfer=None,
    )


def show_input() -> None:
    with st.container(key="appbar"):
        st.html(app_bar("대출 조건 확인", step=2))

    with st.container(key="scroll_cta"):
        with st.container(key="sec_loan"):
            st.html('<div class="sec">얼마가 필요하세요?</div>')
            st.number_input(
                "희망 금액 (만원)",
                min_value=0,
                step=100,
                key="amount_man",
                label_visibility="collapsed",
            )
            with st.container(key="chips", horizontal=True):
                for man in AMOUNT_CHIPS:
                    st.button(f"+{man:,}만", key=f"add_{man}", on_click=add_amount, args=(man,))
            st.html('<div class="lab">대출 기간</div>')
            st.segmented_control(
                "대출 기간",
                [12, 24, 36, 60],
                format_func=lambda m: f"{m}개월",
                key="term",
                required=True,
                width="stretch",
                label_visibility="collapsed",
            )
            st.html('<div class="lab">상환 방식</div>')
            st.segmented_control(
                "상환 방식",
                list(Repayment),
                format_func=lambda r: r.value,
                key="repayment",
                required=True,
                width="stretch",
                label_visibility="collapsed",
            )
            enum_select("대출 목적", Purpose, "purpose")
            if st.session_state.purpose is Purpose.OTHER:
                st.text_input(
                    "어떤 목적인가요?",
                    key="purpose_note",
                    placeholder="어떤 목적인지 적어 주세요",
                    label_visibility="collapsed",
                )
        with st.container(key="sec_me"):
            st.html('<div class="sec">내 정보</div>')
            enum_select("직업", JobType, "job")
            enum_select("연소득", IncomeBand, "income")
            enum_select("기존 대출 상환액", ExistingPaymentBand, "existing")
            enum_select("신용점수", CreditBand, "credit")

    with st.container(key="cta"):
        submitted = st.button("금리 비교하기", key="submit", width="stretch")
    if not submitted:
        return

    customer = read_customer()
    errors = validate_customer(customer)
    if errors:
        st.toast("  \n".join(errors), icon="⚠️")
        return
    with st.spinner("상품을 비교하고 있어요"):
        products, base_month, rate_source = get_products(
            CACHE_PATH, OVERLAY_PATH, api_key=os.getenv("FSS_API_KEY") or None
        )
        st.session_state.result = run_pipeline(
            customer,
            products,
            rate_base_month=base_month,
            rate_source=rate_source,
            llm_key=os.getenv("LLM_API_KEY") or None,
        )
    st.rerun()


def show_result(result: PipelineResult) -> None:
    s = st.session_state
    amount = int(s.amount_man) * WON_PER_MAN
    with st.container(key="appbar"):
        if st.button("뒤로", key="back", icon=":material/arrow_back_ios_new:"):
            del s.result
            st.rerun()
        st.html(app_bar("상품 비교", step=3))

    if result.items:
        best = result.items[0].priced
        assert best is not None
        headline = f"가장 낮은 예상 금리는<br><em>연 {best.expected_rate:.2f}%</em>예요"
    else:
        headline = "조건에 맞는 상품이 없어요<br>조건을 바꿔 보세요"
    parts = [
        f'<div class="block"><div class="hl num">{headline}</div>'
        f'<div class="cond">{int(s.amount_man):,}만원 · {s.term}개월 · '
        f"{s.repayment.value} · 신용 {s.credit.value}</div></div>"
    ]
    if result.items:
        rows = "".join(item_row(item, amount, s.repayment) for item in result.items)
        parts.append(
            f'<div class="block list"><div class="listhead"><div class="sec">'
            f"상품 {len(result.items)}개</div><span>예상 금리 낮은 순</span></div>"
            f'<div class="demo">금리는 실제 공시, 가입 조건은 시연용 가정이에요</div>{rows}</div>'
        )
    if result.excluded:
        rows = "".join(map(excluded_row, result.excluded))
        parts.append(
            f'<details class="block fold"><summary>조건이 맞지 않는 상품 {len(result.excluded)}개'
            f'<span class="chev"></span></summary>{rows}</details>'
        )
    source = "실시간 조회" if result.rate_source is RateSource.LIVE else "저장된 자료"
    month = f"{result.rate_base_month[:4]}년 {int(result.rate_base_month[4:])}월"
    parts.append(
        f'<div class="legal">예상 금리는 금융감독원 {month} 공시({source})의 신용점수 구간별 '
        "평균 금리예요. 실제 금리와 한도는 은행 심사에 따라 달라질 수 있어요.<br>"
        "목적·한도·기간·상환방식·대상 조건은 은행의 실제 조건이 아닌 시연용 가정이에요.</div>"
    )
    with st.container(key="scroll"):
        st.html("".join(parts))


st.set_page_config(page_title="대출 금리 비교", layout="centered")
st.html(ROOT / "assets" / "app.css")

# 결과 화면에서는 입력칸이 사라지므로, 값을 다시 넣어 돌아왔을 때도 남아 있게 한다
for name, default in DEFAULTS.items():
    st.session_state[name] = st.session_state.get(name, default)

if not CACHE_PATH.exists() or not OVERLAY_PATH.exists():
    st.error("공시 자료 파일이 없어요. data/cache 와 data/overlay.json 을 확인해 주세요.")
    st.stop()

if "result" in st.session_state:
    show_result(st.session_state.result)
else:
    show_input()
