from __future__ import annotations

import httpx

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-haiku-5-5"
TIMEOUT_SECONDS = 10.0


def ask_llm(prompt: str, api_key: str, transport: httpx.BaseTransport | None = None) -> str:
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": MODEL,
        "max_tokens": 1024,
        # haiku 5.5는 thinking이 기본으로 켜져 있어서 끔 (느림)
        "thinking": {"type": "disabled"},
        "output_config": {"effort": "low"},
        "messages": [{"role": "user", "content": prompt}],
    }
    with httpx.Client(transport=transport, timeout=TIMEOUT_SECONDS) as client:
        response = client.post(ANTHROPIC_URL, headers=headers, json=body)
        response.raise_for_status()
        data = response.json()
        # max_tokens에 잘렸거나 refusal인 경우
        if data.get("stop_reason") != "end_turn":
            raise ValueError("LLM 답이 끝까지 오지 않았습니다")
        return "".join(b["text"] for b in data["content"] if b["type"] == "text").strip()
