"""화면을 실제로 눌러 보는 테스트. 공시 호출은 가짜로 바꿔서 네트워크를 쓰지 않는다."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from loan_ranker.core.models import Purpose, RateSource
from loan_ranker.sources import repository
from tests.core.samples import PRODUCT

APP = str(Path(__file__).parent.parent / "app.py")


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setattr(Path, "exists", lambda self: True)
    monkeypatch.setattr(
        repository, "get_products", lambda *a, **k: ([PRODUCT], "202611", RateSource.CACHE)
    )
    return AppTest.from_file(APP, default_timeout=30).run()


def test_inputs_survive_going_to_result_and_back(app: AppTest) -> None:
    app.number_input(key="amount_man").set_value(2_000)
    app.selectbox(key="term").set_value(12)
    app.button[0].click().run()
    assert not app.exception
    assert app.button[0].label == "조건 바꾸기"

    app.button[0].click().run()

    assert not app.exception
    assert app.number_input(key="amount_man").value == 2_000
    assert app.selectbox(key="term").value == 12


def test_other_purpose_asks_for_note(app: AppTest) -> None:
    app.selectbox(key="purpose").set_value(Purpose.OTHER).run()
    app.button[0].click().run()
    assert app.toast  # 내용을 안 적으면 안내가 뜨고 입력 화면에 머문다

    app.text_input(key="purpose_note").set_value("사업 운영비")
    app.button[0].click().run()

    assert app.button[0].label == "조건 바꾸기"
