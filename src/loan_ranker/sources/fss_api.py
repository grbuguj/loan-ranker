"""금감원 금융상품한눈에 신용대출 API"""

from __future__ import annotations

from typing import Any

import httpx

FSS_URL = "https://finlife.fss.or.kr/finlifeapi/creditLoanProductsSearch.json"
TOP_FIN_GROUP_NO = "020000"  # 은행권
TIMEOUT_SECONDS = 10.0


class FssApiError(RuntimeError):
    """err_cd가 000이 아닐 때"""


def fetch_credit_loan_rows(
    api_key: str,
    transport: httpx.BaseTransport | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(baseList, optionList)"""
    base_rows: list[dict[str, Any]] = []
    option_rows: list[dict[str, Any]] = []

    with httpx.Client(
        transport=transport, timeout=TIMEOUT_SECONDS, follow_redirects=True
    ) as client:
        page = 1
        while True:
            response = client.get(
                FSS_URL,
                params={"auth": api_key, "topFinGrpNo": TOP_FIN_GROUP_NO, "pageNo": page},
            )
            response.raise_for_status()
            result = response.json()["result"]
            if result.get("err_cd") != "000":
                raise FssApiError(f"공시 API 오류: {result.get('err_msg')}")

            base_rows.extend(result.get("baseList", []))
            option_rows.extend(result.get("optionList", []))
            if page >= int(result.get("max_page_no", 1)):
                break
            page += 1

    return base_rows, option_rows
