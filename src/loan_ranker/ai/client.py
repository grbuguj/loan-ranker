"""LLM 호출. 설명 문장을 다듬을 때만 쓴다. 실패하면 호출한 쪽이 템플릿으로 되돌린다."""

from __future__ import annotations

import httpx

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-haiku-5-5"
TIMEOUT_SECONDS = 10.0


def ask_llm(prompt: str, api_key: str, transport: httpx.BaseTransport | None = None) -> str:
    """프롬프트 하나를 보내고 답 텍스트를 돌려준다. 네트워크 오류는 그대로 올린다."""
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": MODEL,
        "max_tokens": 1024,
        # 짧은 문장만 쓰므로 생각 단계를 꺼서 빨리 받는다 (이 모델은 기본이 켜짐)
        "thinking": {"type": "disabled"},
        "output_config": {"effort": "low"},
        "messages": [{"role": "user", "content": prompt}],
    }
    with httpx.Client(transport=transport, timeout=TIMEOUT_SECONDS) as client:
        response = client.post(ANTHROPIC_URL, headers=headers, json=body)
        response.raise_for_status()
        data = response.json()
        # 길이 제한에 잘렸거나 거절된 답은 쓰지 않는다
        if data.get("stop_reason") != "end_turn":
            raise ValueError("LLM 답이 끝까지 오지 않았습니다")
        return "".join(b["text"] for b in data["content"] if b["type"] == "text").strip()
