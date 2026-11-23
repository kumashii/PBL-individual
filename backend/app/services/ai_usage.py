"""AI を呼んだ回数を 1 日ごとに数え、上限で止める（FR-012、issue #49）。

Groq の無料枠は組織ごと（キーごとでも利用者ごとでもない）なので、アプリ全体で 1 日 1 行に数える。
日の区切りは日本時間（設計書 2 章の ai_usage_daily）。上限は環境変数 GROQ_DAILY_REQUEST_LIMIT。
commit はしない（入口が確定する）。
"""

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AiUsageDaily

TIMEZONE = ZoneInfo("Asia/Tokyo")


class QuotaExceeded(Exception):
    """今日の上限に達した。"""


@dataclass(frozen=True)
class Usage:
    date: date
    used: int
    limit: int

    @property
    def remaining(self) -> int:
        return max(self.limit - self.used, 0)


def today() -> date:
    return datetime.now(TIMEZONE).date()


def current(session: Session) -> Usage:
    day = today()
    used = session.scalar(select(AiUsageDaily.request_count).where(AiUsageDaily.usage_date == day)) or 0
    return Usage(date=day, used=used, limit=get_settings().groq_daily_request_limit)


def reserve(session: Session) -> None:
    """AI を 1 回呼ぶ分を、呼ぶ前に数える。上限なら QuotaExceeded（数えない）。

    行をロックしてから数えるので、ほぼ同時に 2 つ頼まれても上限を超えない（ロックは入口が確定するまで続くので、
    AI の答えを待つ数秒の間、ほかの人の頼みは待つ。少人数で使うアプリなので許す）。
    AI の呼び出しが失敗したときは入口が確定しないので、数えた分も戻る。Groq の無料枠（1,000 回）より
    上限（800 回）を低くしてあるので、失敗の分を数えなくても無料枠は超えない。
    """
    day = today()
    limit = get_settings().groq_daily_request_limit
    session.execute(insert(AiUsageDaily).values(usage_date=day).on_conflict_do_nothing(index_elements=["usage_date"]))
    row = session.scalars(select(AiUsageDaily).where(AiUsageDaily.usage_date == day).with_for_update()).one()
    if row.request_count >= limit:
        raise QuotaExceeded()
    row.request_count += 1
    row.updated_at = datetime.now(TIMEZONE)
    session.flush()


def add_tokens(session: Session, tokens: int) -> None:
    """使ったトークン数を足す。無料枠は 1 日のトークン数にも上限があるので、どれだけ使ったかを残す。"""
    if tokens <= 0:
        return
    session.execute(
        update(AiUsageDaily)
        .where(AiUsageDaily.usage_date == today())
        .values(token_count=AiUsageDaily.token_count + tokens)
    )
