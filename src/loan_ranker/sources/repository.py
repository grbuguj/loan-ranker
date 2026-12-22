"""공시 응답(원본)을 Product 목록으로 바꾼다. 파일 읽기와 변환을 나눠서 테스트하기 쉽게 한다."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx

from loan_ranker.core.models import CreditBand, JobType, Product, Purpose, RateSource, Repayment
from loan_ranker.sources.fss_api import FssApiError, fetch_credit_loan_rows

# 신용 구간 → 공시 응답의 금리 칸 (700점 이하는 601~700 칸으로 대응)
BAND_TO_GRAD_FIELD: dict[CreditBand, str] = {
    CreditBand.GT_900: "crdt_grad_1",
    CreditBand.FROM_801_TO_900: "crdt_grad_4",
    CreditBand.FROM_701_TO_800: "crdt_grad_5",
    CreditBand.LE_700: "crdt_grad_6",
}

GENERAL_CREDIT_TYPE = "1"  # 일반신용대출만 비교한다
LENDING_RATE_TYPE = "A"  # 대출금리 행만 쓴다


def parse_products(
    base_rows: list[dict[str, Any]],
    option_rows: list[dict[str, Any]],
    overlay: Mapping[str, Any],
) -> list[Product]:
    """공시 기본 행과 금리 행을 합쳐서 상품 목록을 만든다."""
    rate_index = {
        (o["fin_co_no"], o["fin_prdt_cd"], o["crdt_prdt_type"]): o
        for o in option_rows
        if o["crdt_lend_rate_type"] == LENDING_RATE_TYPE
    }

    products: list[Product] = []
    for base in base_rows:
        if base["crdt_prdt_type"] != GENERAL_CREDIT_TYPE:
            continue
        key = (base["fin_co_no"], base["fin_prdt_cd"], base["crdt_prdt_type"])
        product_id = "_".join(key)
        rate_row = rate_index.get(key)  # 대출금리 행이 없는 상품도 있다

        rates = {
            band: (rate_row.get(field) if rate_row else None)
            for band, field in BAND_TO_GRAD_FIELD.items()
        }
        rule = {**overlay["default"], **overlay.get("products", {}).get(product_id, {})}

        products.append(
            Product(
                product_id=product_id,
                company_name=base["kor_co_nm"],
                product_name=base["fin_prdt_nm"],
                rates_by_band=rates,
                rate_avg=rate_row.get("crdt_grad_avg") if rate_row else None,
                purposes=frozenset(Purpose[p] for p in rule["purposes"]),
                max_amount=int(rule["max_amount"]),
                terms_months=frozenset(int(t) for t in rule["terms_months"]),
                repayments=frozenset(Repayment[r] for r in rule["repayments"]),
                eligible_jobs=frozenset(JobType[j] for j in rule["eligible_jobs"]),
            )
        )
    return products


def load_products(cache_path: Path, overlay_path: Path) -> tuple[list[Product], str]:
    """캐시 파일과 overlay 파일을 읽어 (상품 목록, 공시 기준월)을 돌려준다."""
    raw = json.loads(cache_path.read_text(encoding="utf-8"))
    result = raw[0]["result"]
    overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
    products = parse_products(result["baseList"], result["optionList"], overlay)
    base_month = result["baseList"][0]["dcls_month"]
    return products, base_month


def save_cache(
    cache_path: Path, base_rows: list[dict[str, Any]], option_rows: list[dict[str, Any]]
) -> None:
    """실시간으로 받은 결과를 캐시 파일에 저장한다. 다음 실행의 대비책이 된다."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [{"result": {"baseList": base_rows, "optionList": option_rows}}]
    cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def get_products(
    cache_path: Path,
    overlay_path: Path,
    api_key: str | None,
    transport: httpx.BaseTransport | None = None,
) -> tuple[list[Product], str, RateSource]:
    """실시간 호출을 먼저 시도하고, 실패하면 캐시 파일로 대신한다.

    반환: (상품 목록, 공시 기준월, 금리 출처)
    """
    overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
    if api_key:
        try:
            base_rows, option_rows = fetch_credit_loan_rows(api_key, transport=transport)
            if base_rows:
                save_cache(cache_path, base_rows, option_rows)
                products = parse_products(base_rows, option_rows, overlay)
                return products, base_rows[0]["dcls_month"], RateSource.LIVE
        except (FssApiError, httpx.HTTPError, ValueError, KeyError):
            pass  # 아래에서 캐시로 대신한다
    products, base_month = load_products(cache_path, overlay_path)
    return products, base_month, RateSource.CACHE
