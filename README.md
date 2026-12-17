# loan-ranker

고객정보 확인(성향표) 결과로 맞지 않는 대출상품을 거르고, 고객의 신용점수 구간 공시 평균 금리가 낮은 순으로 정렬해 보여주는 Streamlit 데모.

## 개발 환경

```powershell
uv sync                              # 가상환경과 패키지 설치
copy .env.example .env               # 키 입력 (.env는 커밋하지 않음)
uv run python -m pre_commit install  # 커밋할 때 자동 검사
```

## 자주 쓰는 명령

```powershell
uv run streamlit run app.py   # 화면 실행
uv run python -m pytest       # 테스트 + 커버리지
uv run python -m mypy         # 타입 검사
uv run ruff check .           # 린트
uv run ruff format .          # 포맷
```

이 PC의 애플리케이션 제어 정책이 `.venv\Scripts`의 일부 실행 파일(pytest.exe, mypy.exe 등)을 막는다. 그래서 `uv run pytest` 대신 `uv run python -m pytest`처럼 모듈로 실행한다.
