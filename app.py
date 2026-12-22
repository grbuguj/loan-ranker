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

CSS = """
<style>
:root { --blue:#3182F6; --text:#191F28; --mid:#4E5968; --sub:#6B7684; --bg:#F2F4F6; }
header[data-testid="stHeader"], footer { display: none; }
[data-testid="stAppViewContainer"], [data-testid="stMain"] { background: var(--bg); }
[data-testid="stMain"] { overflow: hidden; }
html, body, .stApp, .stApp button, .stApp input {
  font-family: Pretendard, -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
}

/* 앱 틀: 화면 높이에 딱 맞고, 바깥은 스크롤되지 않는다 */
[data-testid="stMainBlockContainer"] {
  position: relative; box-sizing: border-box; width: 100%; max-width: 430px;
  height: 100dvh; padding: 0; background: #fff; overflow: hidden;
}
@media (min-width: 640px) {
  [data-testid="stMainBlockContainer"] {
    height: min(820px, calc(100dvh - 32px)); margin-top: 16px;
    border-radius: 32px; box-shadow: 0 8px 40px rgba(0, 27, 55, .10);
  }
}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] { gap: 10px; }

/* 내용이 길면 이 안에서만 스크롤되고, 아래 버튼은 그대로 있다 */
.st-key-scroll {
  position: absolute; inset: 0 0 86px; width: auto !important; box-sizing: border-box;
  display: block !important; overflow: hidden auto; padding: 24px 20px 8px; scrollbar-width: none;
}
.st-key-scroll > * + * { margin-top: 10px; }

/* 입력칸: 휴대폰에서도 두 칸씩 나란히 */
[data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 10px; }
[data-testid="stColumn"] { min-width: 0 !important; flex: 1 1 0 !important; }
[data-testid="stWidgetLabel"] p { font-size: 13px; color: var(--sub); }
.stApp input { font-size: 16px; }

/* 아래 고정 버튼 */
.st-key-cta { position: absolute; left: 20px; right: 20px; bottom: 20px; width: auto !important; }
.st-key-cta button {
  height: 54px; border: 0; border-radius: 16px; background: var(--blue); color: #fff;
}
.st-key-cta button:hover, .st-key-cta button:active { background: #1B64DA; color: #fff; }
.st-key-cta button p { font-size: 17px; font-weight: 700; }

.title { font-size: 22px; font-weight: 700; color: var(--text); line-height: 1.35; }
.desc { font-size: 13px; color: var(--sub); margin-top: 4px; }

.best { background: var(--blue); color: #fff; border-radius: 20px; padding: 16px 18px; }
.best .top { display: flex; justify-content: space-between; font-size: 13px; }
.best .name { font-size: 16px; font-weight: 700; margin-top: 6px; }
.best .rate { font-size: 32px; font-weight: 800; line-height: 1.2; }
.best .pay { font-size: 14px; }
.best { line-height: 1.4; }
.list { margin-top: 8px; }
.list details { border-bottom: 1px solid var(--bg); }
.list summary {
  display: grid; grid-template-columns: 24px 1fr auto; align-items: center; gap: 8px;
  padding: 7px 0; cursor: pointer; list-style: none; line-height: 1.3;
}
.list summary::-webkit-details-marker { display: none; }
.no { font-size: 14px; font-weight: 700; color: var(--blue); }
.bank { font-size: 15px; font-weight: 600; color: var(--text); }
.pay-s { font-size: 12px; color: var(--sub); }
.rate-s { font-size: 16px; font-weight: 700; color: var(--text); }
.warn { font-size: 11px; font-weight: 600; color: #B45309; background: #FFF4E5;
  border-radius: 6px; padding: 2px 6px; margin-left: 4px; }
.more { font-size: 13px; color: var(--mid); line-height: 1.55; background: #F9FAFB;
  border-radius: 12px; padding: 10px 12px; margin-bottom: 10px; }
.sect { font-size: 13px; font-weight: 700; color: var(--mid); margin: 16px 0 4px; }
.assume { display: inline-block; font-size: 12px; color: var(--mid); background: var(--bg);
  border-radius: 8px; padding: 4px 8px; margin-top: 8px; }
.foot { font-size: 11px; color: var(--sub); margin-top: 12px; }
</style>
"""


def enum_select[E: Enum](label: str, enum_cls: type[E], key: str) -> E:
    """Enum 값을 한글 라벨로 고르게 하는 선택 상자. 글자 입력은 막아 키보드가 안 뜨게 한다."""
    return st.selectbox(
        label, list(enum_cls), format_func=lambda e: e.value, key=key, filter_mode=None
    )


def bank_name(item: RankedItem) -> str:
    return escape(item.product.company_name.replace("주식회사", "").strip())


def warn_badge(item: RankedItem) -> str:
    return '<span class="warn">상환 부담</span>' if item.filter.status is RuleStatus.WARN else ""


def best_card(item: RankedItem) -> str:
    """1위 상품을 크게 보여 주는 카드."""
    assert item.priced is not None  # 순위 항목은 항상 가격이 있다
    return (
        f'<div class="best"><div class="top"><span>예상 금리가 가장 낮아요</span>'
        f"<span>{warn_badge(item)}</span></div>"
        f'<div class="name">{bank_name(item)} · {escape(item.product.product_name)}</div>'
        f'<div class="rate">{item.priced.expected_rate:.2f}%</div>'
        f'<div class="pay">월 {item.priced.monthly_payment:,}원 · '
        f"총이자 {item.priced.total_interest:,}원</div></div>"
    )


def item_row(item: RankedItem) -> str:
    """순위 한 줄. 누르면 설명이 펼쳐진다."""
    assert item.priced is not None
    return (
        f'<details><summary><span class="no">{item.rank}</span>'
        f'<span><span class="bank">{bank_name(item)}</span>{warn_badge(item)}'
        f'<br><span class="pay-s">월 {item.priced.monthly_payment:,}원</span></span>'
        f'<span class="rate-s">{item.priced.expected_rate:.2f}%</span></summary>'
        f'<div class="more"><b>{escape(item.product.product_name)}</b><br>'
        f"{escape(item.explanation)}</div></details>"
    )


def excluded_row(item: RankedItem) -> str:
    """제외된 상품 한 줄. 누르면 사유가 펼쳐진다."""
    reasons = "<br>".join(
        escape(r.reason) for r in item.filter.rules if r.status is RuleStatus.EXCLUDE and r.reason
    )
    return (
        f'<details><summary><span class="no">–</span><span class="bank">{bank_name(item)}</span>'
        f'<span class="pay-s">사유 보기</span></summary><div class="more">{reasons}</div></details>'
    )


def read_customer() -> Customer:
    """화면에 입력된 값을 고객 양식으로 옮긴다."""
    s = st.session_state
    return Customer(
        purpose=s.purpose,
        purpose_note=s.purpose_note or None,
        amount=int(s.amount_man) * WON_PER_MAN,
        term_months=s.term,
        repayment=s.repayment,
        job_type=s.job,
        income_band=s.income,
        existing_payment_band=s.existing,
        credit_band=s.credit,
        salary_transfer=None,
    )


def show_input() -> None:
    with st.container(key="scroll"):
        st.html(
            '<div class="title">나에게 맞는 대출 찾기</div>'
            '<div class="desc">은행 신용대출을 예상 금리가 낮은 순서로 보여 드려요</div>'
        )
        st.number_input("희망 금액 (만원)", min_value=0, step=100, key="amount_man")
        left, right = st.columns(2)
        with left:
            enum_select("대출 목적", Purpose, "purpose")
            enum_select("상환 방식", Repayment, "repayment")
            enum_select("연소득", IncomeBand, "income")
        with right:
            st.selectbox(
                "대출 기간",
                [12, 24, 36, 60],
                format_func=lambda m: f"{m}개월",
                key="term",
                filter_mode=None,
            )
            enum_select("직업", JobType, "job")
            enum_select("기존 대출 상환액", ExistingPaymentBand, "existing")
        enum_select("신용점수", CreditBand, "credit")
        if st.session_state.purpose is Purpose.OTHER:
            st.text_input("어떤 목적인가요?", key="purpose_note")

    with st.container(key="cta"):
        submitted = st.button("상품 찾아보기", width="stretch")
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
    parts = [
        f'<div class="title">받을 수 있는 상품 {len(result.items)}개</div>'
        f'<div class="desc">{int(s.amount_man):,}만원 · {s.term}개월 · '
        f"{s.repayment.value} · {s.credit.value}</div>"
        '<div class="assume">목적·한도·기간·상환방식·대상 조건은 시연용 가정이에요</div>'
    ]
    if result.items:
        parts.append(f'<div style="margin-top:12px">{best_card(result.items[0])}</div>')
        parts.append(f'<div class="list">{"".join(map(item_row, result.items[1:]))}</div>')
    else:
        parts.append('<div class="more">조건에 맞는 상품이 없어요. 조건을 바꿔 보세요.</div>')
    if result.excluded:
        rows = "".join(map(excluded_row, result.excluded))
        parts.append(f'<div class="sect">제외된 상품 {len(result.excluded)}개</div>')
        parts.append(f'<div class="list">{rows}</div>')
    source = "실시간 조회" if result.rate_source is RateSource.LIVE else "저장된 자료"
    month = f"{result.rate_base_month[:4]}년 {int(result.rate_base_month[4:])}월"
    parts.append(f'<div class="foot">금리: 금융감독원 {month} 공시 · {source}</div>')

    with st.container(key="scroll"):
        st.html("".join(parts))
    with st.container(key="cta"):
        if st.button("조건 바꾸기", width="stretch"):
            del s.result
            st.rerun()


st.set_page_config(page_title="대출 찾기", layout="centered")
st.html(CSS)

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
