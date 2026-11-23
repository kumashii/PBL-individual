"""Groq（AI）を呼ぶ処理（issue #49）。

OpenAI 互換の chat completions を requests で呼ぶ。SDK を足さないのは、使うのが 1 つの呼び方だけで、
辞書（app.services.dictionary）と同じ書き方にそろえられるため。
API キーはログに出さない。
"""

import json
import logging
from dataclasses import dataclass

import requests

from app.config import get_settings

logger = logging.getLogger("groq")

BASE_URL = "https://api.groq.com/openai/v1"
# 20 行まとめて頼むと、考える時間を含めて数秒かかる（2026-11-23 の試しで 7 行 3 秒）。余裕を持たせる。
REQUEST_TIMEOUT_SECONDS = 30


class AiUnavailable(Exception):
    """キーが無い、つながらない、想定しない答えが返った。利用者には「今は使えない」と伝える。"""


class AiRateLimited(Exception):
    """Groq の 1 分あたりの上限に当たった（429）。少し待てば使える。"""

    def __init__(self, retry_after_seconds: float) -> None:
        super().__init__(f"retry after {retry_after_seconds}s")
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class ChatResult:
    content: object
    total_tokens: int


def is_configured() -> bool:
    return bool(get_settings().groq_api_key.strip())


def chat_json(system: str, user: str) -> ChatResult:
    """system と user の指示を送り、JSON の答えを返す。"""
    settings = get_settings()
    key = settings.groq_api_key.strip()
    if not key:
        raise AiUnavailable("GROQ_API_KEY is not set")

    body = {
        "model": settings.groq_model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
        # gpt-oss は答える前に考える。その分もトークンに数えられ、無料枠（1 日 20 万）を早く使うので少なめにする。
        "reasoning_effort": "low",
        # 同じ字幕にはなるべく同じ読みを返してほしいので、ばらつきを抑える。
        "temperature": 0.2,
    }
    try:
        response = requests.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=body,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        logger.warning("groq request failed: error=%s", type(exc).__name__)
        raise AiUnavailable(type(exc).__name__) from exc

    if response.status_code == 429:
        retry_after = _retry_after(response)
        logger.warning("groq rate limited: retry_after=%s", retry_after)
        raise AiRateLimited(retry_after)
    if response.status_code != 200:
        logger.warning("groq returned status: status=%s", response.status_code)
        raise AiUnavailable(f"status {response.status_code}")

    try:
        payload = response.json()
        text = payload["choices"][0]["message"]["content"]
        content = json.loads(text)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.warning("groq returned invalid json")
        raise AiUnavailable("invalid json") from exc

    usage = payload.get("usage") if isinstance(payload, dict) else None
    total = usage.get("total_tokens") if isinstance(usage, dict) else None
    return ChatResult(content=content, total_tokens=total if isinstance(total, int) else 0)


def _retry_after(response: requests.Response) -> float:
    try:
        return max(float(response.headers.get("retry-after", "")), 1.0)
    except ValueError:
        # 書いてなければ、1 分の上限が戻るまでの目安として少し待ってもらう。
        return 10.0
