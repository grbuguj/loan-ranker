"""LLM 호출. 설명 문장을 다듬을 때만 쓴다. 실패하면 호출한 쪽이 템플릿으로 되돌린다."""

from __future__ import annotations

import httpx

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-haiku-5-5"
TIMEOUT_SECONDS = 15.0


def ask_llm(prompt: str, api_key: str, transport: httpx.BaseTransport | None = None) -> str:
    """프롬프트 하나를 보내고 답 텍스트를 돌려준다. 네트워크 오류는 그대로 올린다."""
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": MODEL,
        "max_tokens": 300,
        "messages": [{"role": "user", "content": prompt}],
    }
    with httpx.Client(transport=transport, timeout=TIMEOUT_SECONDS) as client:
        response = client.post(ANTHROPIC_URL, headers=headers, json=body)
        response.raise_for_status()
        blocks = response.json()["content"]
        return "".join(b["text"] for b in blocks if b["type"] == "text").strip()
