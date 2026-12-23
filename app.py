"""휴대폰 앱처럼 쓰는 Streamlit 화면. 실행: uv run python -m streamlit run app.py

입력 화면과 결과 화면을 오간다. PC에서 열어도 가운데에 휴대폰 크기로 보인다.
"""

import os
import shutil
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
from loan_ranker.core.ranker import sort_by_lowest_rate
from loan_ranker.core.validate import validate_customer
from loan_ranker.pipeline import run_pipeline
from loan_ranker.sources.repository import get_products

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
CACHE_PATH = ROOT / "data" / "cache" / "raw_fss_20261217.json"
SNAPSHOT_PATH = ROOT / "data" / "fss_snapshot.json"
OVERLAY_PATH = ROOT / "data" / "overlay.json"
WON_PER_MAN = 10_000

# 반드시 답해야 하는 항목. 하나라도 비면 결과를 보여 주지 않는다
REQUIRED = {
    "amount_man": "희망 금액",
    "term": "대출 기간",
    "repayment": "상환 방식",
    "purpose": "대출 목적",
    "job": "직업",
    "income": "연소득",
    "existing": "기존 대출 상환액",
    "credit": "신용점수",
}
# 화면을 오가도 유지할 입력값. 처음에는 모두 비어 있다
INPUT_KEYS = [*REQUIRED, "purpose_note", "salary"]

# 시연용 가상 고객 3명
DEMO_CUSTOMERS: dict[str, dict[str, object]] = {
    "A": {
        "amount_man": 1_000,
        "term": 36,
        "repayment": Repayment.EQUAL_PAYMENT,
        "purpose": Purpose.LIVING,
        "job": JobType.EMPLOYEE,
        "income": IncomeBand.FROM_30M_TO_50M,
        "existing": ExistingPaymentBand.LT_500K,
        "credit": CreditBand.FROM_701_TO_800,
        "salary": True,
    },
    "B": {
        "amount_man": 3_000,
        "term": 12,
        "repayment": Repayment.BULLET,
        "purpose": Purpose.LIVING,
        "job": JobType.EMPLOYEE,
        "income": IncomeBand.GE_50M,
        "existing": ExistingPaymentBand.NONE,
        "credit": CreditBand.GT_900,
    },
    "C": {
        "amount_man": 2_000,
        "term": 36,
        "repayment": Repayment.EQUAL_PAYMENT,
        "purpose": Purpose.REFINANCE,
        "job": JobType.SELF_EMPLOYED,
        "income": IncomeBand.FROM_30M_TO_50M,
        "existing": ExistingPaymentBand.LT_500K,
        "credit": CreditBand.FROM_701_TO_800,
    },
}

VIEW_MINE, VIEW_LOWEST = "내 예상 금리순", "최저금리순"

MAX_AMOUNT_MAN = 10_000
AMOUNT_CHIPS = [100, 500, 1_000]

# 공시의 정식 이름이 길거나 낯선 은행은 흔히 부르는 이름으로 보여 준다
SHORT_NAMES = {"한국스탠다드차타드은행": "SC제일은행", "중소기업은행": "기업은행"}


def enum_select[E: Enum](label: str, enum_cls: type[E], key: str) -> E | None:
    """Enum 값을 한글 라벨로 고르게 하는 선택 상자. 글자 입력은 막아 키보드가 안 뜨게 한다."""
    return st.selectbox(
        f"{label} :blue[*]",
        list(enum_cls),
        format_func=lambda e: e.value,
        key=key,
        filter_mode=None,
        placeholder="선택",
    )


def bank_name(item: RankedItem) -> str:
    name = item.product.company_name.replace("주식회사", "").strip()
    return escape(SHORT_NAMES.get(name, name))


def product_name(item: RankedItem) -> str:
    # 공시 원문에 줄바꿈이 섞여 있다
    return escape("".join(item.product.product_name.splitlines()))


def ai_text(text: str, source: TextSource) -> str:
    """AI가 쓴 문장에만 AI 표시를 붙인다."""
    mark = '<span class="ai">AI</span>' if source is TextSource.AI else ""
    return f"{mark}{escape(text)}"


def app_bar(title: str, step: int) -> str:
    """상단 바와 진행 막대. 고객정보 확인(1) → 조건 입력(2) → 상품 비교(3) → 신청(4)."""
    return (
        f'<div class="bar">{title}<span><b>{step}</b> / 4</span></div>'
        f'<div class="track"><i style="width:{step * 25}%"></i></div>'
    )


def loading(text: str) -> str:
    """앱 화면 전체를 덮는 로딩 표시."""
    return (
        f'<div class="load" role="status"><i></i><b>{text}</b>'
        "<span>잠시만 기다려 주세요</span></div>"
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

    reason = ai_text(item.explanation, item.explanation_source)
    detail = f'<div class="reason">{reason}</div>'
    detail += key_value(monthly_label, f"{monthly:,}원")
    if is_bullet:
        detail += key_value("만기에 갚을 원금", f"{amount:,}원")
    detail += key_value("총이자", f"{interest:,}원")
    detail += key_value("총 상환금액", f"{amount + interest:,}원", "sum")
    detail += "".join(f'<div class="caution">{w}</div>' for w in warnings)

    name = bank_name(item)
    product = product_name(item)
    return (
        f'<details class="item {"first" if item.rank == 1 else ""}"><summary>'
        f'<span class="no num">{item.rank}</span><span class="logo">{name[0]}</span>'
        f'<div><div class="bank">{name}{tag}</div>'
        f'<div class="prod">{product}</div></div>'
        f'<div class="right num"><div class="rate">연 {item.priced.expected_rate:.2f}%</div>'
        f'<div class="pay">월 {monthly:,}원</div></div>'
        f'<span class="chev"></span></summary><div class="detail">{detail}</div></details>'
    )


def lowest_row(position: int, item: RankedItem, lowest: float) -> str:
    """최저금리순 한 줄. 오른쪽 아래에 이 고객이 실제로 받을 금리와 순위를 함께 보여 준다."""
    if item.priced is None:
        mine = '<span class="no-fit">나는 조건 안 맞음</span>'
    else:
        mine = f"나는 {item.priced.expected_rate:.2f}% · {item.rank}위"
    name = bank_name(item)
    return (
        f'<div class="low"><span class="no num">{position}</span>'
        f'<span class="logo">{name[0]}</span><div><div class="bank">{name}</div>'
        f'<div class="prod">{product_name(item)}</div></div>'
        f'<div class="right num"><div class="rate">최저 {lowest:.2f}%</div>'
        f'<div class="pay">{mine}</div></div></div>'
    )


def gap_message(by_lowest: list[tuple[RankedItem, float]]) -> str:
    """최저금리 상위 3개 중 이 고객에게 순위가 가장 많이 밀리는 상품을 한 줄로 알려 준다."""
    top = [(position, item) for position, (item, _) in enumerate(by_lowest[:3], start=1)]
    excluded = next(((p, i) for p, i in top if i.rank is None), None)
    if excluded:
        position, item = excluded
        return f"최저금리 {position}위 {bank_name(item)}, 내 조건에는 안 맞아요"
    drops = [(item.rank - position, position, item) for position, item in top if item.rank]
    if drops:
        drop, position, item = max(drops, key=lambda d: d[0])
        if drop > 0:
            return f"최저금리 {position}위 {bank_name(item)}, 나에게는 {item.rank}위예요"
    return "이 고객은 최저금리 상위 상품이 그대로 유리해요"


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


def fill_demo(name: str) -> None:
    """가상 고객의 답을 한 번에 채운다."""
    for key in INPUT_KEYS:
        st.session_state[key] = DEMO_CUSTOMERS[name].get(key)


def missing_answers() -> list[str]:
    """아직 답하지 않은 필수 항목 이름."""
    return [label for key, label in REQUIRED.items() if st.session_state[key] is None]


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
        salary_transfer=s.salary,
    )


def show_input() -> None:
    with st.container(key="appbar"):
        st.html(app_bar("대출 조건 확인", step=2))

    with st.container(key="scroll_cta"):
        with st.container(key="sec_loan"):
            with st.container(key="demo", horizontal=True):
                st.html('<div class="sec">얼마가 필요하세요?</div>')
                for name in DEMO_CUSTOMERS:
                    st.button(f"고객 {name}", key=f"demo_{name}", on_click=fill_demo, args=(name,))
            st.number_input(
                "희망 금액 (만원)",
                min_value=0,
                step=100,
                key="amount_man",
                placeholder="0",
                label_visibility="collapsed",
            )
            with st.container(key="chips", horizontal=True):
                for man in AMOUNT_CHIPS:
                    st.button(f"+{man:,}만", key=f"add_{man}", on_click=add_amount, args=(man,))
            st.html('<div class="lab">대출 기간 <em>*</em></div>')
            st.segmented_control(
                "대출 기간",
                [12, 24, 36, 60],
                format_func=lambda m: f"{m}개월",
                key="term",
                required=True,
                width="stretch",
                label_visibility="collapsed",
            )
            st.html('<div class="lab">상환 방식 <em>*</em></div>')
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
            st.html(
                '<div class="sec">내 정보</div><div class="why-ask">금융소비자보호법 제17조에 따라 '
                "상품을 보여 드리기 전에 확인해요 <em>* 필수</em></div>"
            )
            enum_select("직업", JobType, "job")
            enum_select("연소득", IncomeBand, "income")
            enum_select("기존 대출 상환액", ExistingPaymentBand, "existing")
            enum_select("신용점수", CreditBand, "credit")
            st.selectbox(
                "급여이체 (선택)",
                [True, False],
                format_func=lambda v: "함" if v else "안 함",
                key="salary",
                filter_mode=None,
                placeholder="선택 안 함",
            )

    with st.container(key="cta"):
        submitted = st.button("금리 비교하기", key="submit", width="stretch")
    if not submitted:
        return

    missing = missing_answers()
    if missing:
        st.toast(f"필수 항목을 입력해 주세요: {', '.join(missing)}", icon="⚠️")
        return
    customer = read_customer()
    errors = validate_customer(customer)
    if errors:
        st.toast("  \n".join(errors), icon="⚠️")
        return
    with st.container(key="loading"):
        message = st.empty()
    message.html(loading("은행별 공시 금리를 확인하고 있어요"))
    products, base_month, rate_source = get_products(
        CACHE_PATH, OVERLAY_PATH, api_key=os.getenv("FSS_API_KEY") or None
    )
    message.html(loading("내 조건에 맞는 상품을 비교하고 있어요"))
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

    summary_title = "AI 상황 요약" if result.summary_source is TextSource.AI else "상황 요약"
    if result.items:
        best = result.items[0].priced
        assert best is not None
        headline = f"가장 낮은 예상 금리는<br><em>연 {best.expected_rate:.2f}%</em>예요"
    else:
        headline = "조건에 맞는 상품이 없어요<br>조건을 바꿔 보세요"
    parts = [
        f'<div class="block"><div class="hl num">{headline}</div>'
        f'<div class="cond">{int(s.amount_man):,}만원 · {s.term}개월 · '
        f"{s.repayment.value} · {escape(result.purpose_label)} · 신용 {s.credit.value}</div>"
        f'<div class="sum"><b>{summary_title}</b>{escape(result.summary)}</div></div>'
    ]
    with st.container(key="scroll"):
        st.html("".join(parts))
        view = st.segmented_control(
            "정렬 기준",
            [VIEW_MINE, VIEW_LOWEST],
            default=VIEW_MINE,
            key="view",
            required=True,
            width="stretch",
            label_visibility="collapsed",
        )
        lists = lowest_view(result) if view == VIEW_LOWEST else my_view(result, amount)
        st.html(lists + legal_note(result))


def lowest_view(result: PipelineResult) -> str:
    """광고처럼 최저금리만 보고 정렬한 목록."""
    by_lowest = sort_by_lowest_rate([*result.items, *result.excluded])
    rows = "".join(
        lowest_row(position, item, rate) for position, (item, rate) in enumerate(by_lowest, start=1)
    )
    return (
        f'<div class="block list"><div class="gap">{gap_message(by_lowest)}</div>'
        '<div class="demo">최저금리는 신용점수 구간별 공시 평균 중 가장 낮은 값이에요</div>'
        f"{rows}</div>"
    )


def my_view(result: PipelineResult, amount: int) -> str:
    """이 고객이 받을 금리로 정렬한 목록과 제외된 상품."""
    s = st.session_state
    parts = []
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
    return "".join(parts)


def legal_note(result: PipelineResult) -> str:
    source = "실시간 조회" if result.rate_source is RateSource.LIVE else "저장된 자료"
    month = f"{result.rate_base_month[:4]}년 {int(result.rate_base_month[4:])}월"
    salary = (
        "급여이체 같은 우대금리는 공시 평균에 이미 반영돼 있어 따로 빼지 않았어요.<br>"
        if st.session_state.salary
        else ""
    )
    return (
        f'<div class="legal">예상 금리는 금융감독원 {month} 공시({source})의 신용점수 구간별 '
        "평균 금리예요. 실제 금리와 한도는 은행 심사에 따라 달라질 수 있어요.<br>"
        f"{salary}"
        "목적·한도·기간·상환방식·대상 조건은 은행의 실제 조건이 아닌 시연용 가정이에요.</div>"
    )


st.set_page_config(page_title="대출 금리 비교", layout="centered")
st.html(ROOT / "assets" / "app.css")

# 결과 화면에서는 입력칸이 사라지므로, 값을 다시 넣어 돌아왔을 때도 남아 있게 한다
for input_key in INPUT_KEYS:
    st.session_state[input_key] = st.session_state.get(input_key)

# 저장소를 새로 받으면 저장본이 없으므로, 함께 들어 있는 공시 자료로 시작한다
if not CACHE_PATH.exists() and SNAPSHOT_PATH.exists():
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SNAPSHOT_PATH, CACHE_PATH)

if not CACHE_PATH.exists() or not OVERLAY_PATH.exists():
    st.error("공시 자료 파일이 없어요. data/cache 와 data/overlay.json 을 확인해 주세요.")
    st.stop()

if "result" in st.session_state:
    show_result(st.session_state.result)
else:
    show_input()
