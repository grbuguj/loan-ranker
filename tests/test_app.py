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


def _on_result_screen(app: AppTest) -> bool:
    return any(button.key == "back" for button in app.button)


@pytest.fixture
def filled(app: AppTest) -> AppTest:
    return app.button(key="demo_A").click().run()


def test_inputs_survive_going_to_result_and_back(filled: AppTest) -> None:
    app = filled
    app.number_input(key="amount_man").set_value(2_000)
    app.segmented_control(key="term").set_value(12)
    app.button(key="submit").click().run()
    assert not app.exception
    assert _on_result_screen(app)

    app.button(key="back").click().run()

    assert not app.exception
    assert app.number_input(key="amount_man").value == 2_000
    assert app.segmented_control(key="term").value == 12


def test_amount_chip_adds_but_stops_at_limit(filled: AppTest) -> None:
    app = filled
    app.button(key="add_500").click().run()
    assert app.number_input(key="amount_man").value == 1_500

    app.number_input(key="amount_man").set_value(9_800)
    app.button(key="add_500").click().run()

    assert app.number_input(key="amount_man").value == 10_000


def test_other_purpose_asks_for_note(filled: AppTest) -> None:
    app = filled
    app.selectbox(key="purpose").set_value(Purpose.OTHER).run()
    app.button(key="submit").click().run()
    assert app.toast  # 내용을 안 적으면 안내가 뜨고 입력 화면에 머문다

    app.text_input(key="purpose_note").set_value("사업 운영비")
    app.button(key="submit").click().run()

    assert _on_result_screen(app)


def test_blank_required_answers_block_result(app: AppTest) -> None:
    app.button(key="submit").click().run()

    assert not app.exception
    assert "신용점수" in app.toast[0].value
    assert not _on_result_screen(app)


def test_result_can_switch_to_lowest_rate_order(filled: AppTest) -> None:
    app = filled
    app.button(key="submit").click().run()
    app.segmented_control(key="view").set_value("최저금리순").run()

    assert not app.exception
    assert _on_result_screen(app)
