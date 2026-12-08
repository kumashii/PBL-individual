"""プロフィール（表示名と学習の記録）の中身（issue #76）。

API の入口（app/api/profile.py）からも、テストからも呼べるようにする（docs/workflow-rules.md「コードの書き方」）。
保存の確定（commit）はしない。入口がまとめて行う。
学習の記録は、今ある単語帳の行（保存した日時と復習の最後の答え）から数える。新しい記録は増やさない（issue #76）。
"""

import unicodedata
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User, VocabularyItem

DISPLAY_NAME_MAX_LENGTH = 20
# 週の区切りは日本時間で数える。利用者は日本の人で、UTC で区切ると月曜の朝 9 時までが前の週に入ってしまうため。
# 日本には夏時間が無いので、tzdata に頼らず +9 時間で固定する。
JST = timezone(timedelta(hours=9))
WEEKS_SHOWN = 8


class InvalidDisplayName(Exception):
    """保存できない表示名のとき。message は利用者向けの日本語。"""


@dataclass(frozen=True)
class WeekCount:
    # その週の月曜日（日本時間）。
    week_start: date
    # その週に新しく保存した単語の数。
    saved: int
    # その週の終わりに単語帳にあった単語の数。
    total: int


@dataclass(frozen=True)
class ProfileStats:
    vocabulary_count: int
    # 復習で一度でも答えた単語の数（覚えた + まだ）。
    reviewed_count: int
    known_count: int
    learning_count: int
    unreviewed_count: int
    weeks: list[WeekCount]


def normalize_display_name(value: str) -> str:
    """前後の空白を除き、保存できる表示名か確かめる。だめなら InvalidDisplayName。"""
    name = value.strip()
    if not name:
        raise InvalidDisplayName("名前を入力してください。")
    # 改行やタブなどの制御文字は、メニューの 1 行の表示を崩すので入れさせない。
    if any(unicodedata.category(char) == "Cc" for char in name):
        raise InvalidDisplayName("名前に使えない文字が含まれています。")
    if len(name) > DISPLAY_NAME_MAX_LENGTH:
        raise InvalidDisplayName(f"名前は {DISPLAY_NAME_MAX_LENGTH} 文字以内にしてください。")
    return name


def update_display_name(session: Session, user: User, value: str) -> User:
    user.display_name = normalize_display_name(value)
    session.flush()
    return user


def get_stats(session: Session, user_id: uuid.UUID, today: date) -> ProfileStats:
    """ログイン中の人の単語帳から、学習の記録を数える。today は日本時間の今日（テストで日付を決めるため引数にする）。"""
    counts = dict(
        session.execute(
            select(VocabularyItem.review_status, func.count())
            .where(VocabularyItem.user_id == user_id)
            .group_by(VocabularyItem.review_status)
        ).all()
    )
    known = counts.get("known", 0)
    learning = counts.get("learning", 0)
    unreviewed = counts.get("unknown", 0)

    created = session.scalars(select(VocabularyItem.created_at).where(VocabularyItem.user_id == user_id)).all()
    return ProfileStats(
        vocabulary_count=known + learning + unreviewed,
        reviewed_count=known + learning,
        known_count=known,
        learning_count=learning,
        unreviewed_count=unreviewed,
        weeks=_weekly_counts([moment.astimezone(JST).date() for moment in created], today),
    )


def _weekly_counts(saved_dates: list[date], today: date) -> list[WeekCount]:
    """今週を含む最近 WEEKS_SHOWN 週の、保存した数と、週の終わりの合計。古い週から並べる。

    単語帳から消した単語は数に入らない（行が残らないため）。合計は「今ある単語のうち、その週までに保存したもの」になる。
    """
    this_monday = today - timedelta(days=today.weekday())
    weeks = []
    for back in range(WEEKS_SHOWN - 1, -1, -1):
        start = this_monday - timedelta(weeks=back)
        end = start + timedelta(days=7)
        weeks.append(
            WeekCount(
                week_start=start,
                saved=sum(1 for day in saved_dates if start <= day < end),
                total=sum(1 for day in saved_dates if day < end),
            )
        )
    return weeks


# プロフィールのアイコン（issue #80）

# 選べる動物。絵はフロントエンド（components/Avatar）に同梱し、ここでは名前だけを持つ。
AVATAR_ANIMALS = (
    "bear",
    "cat",
    "dog",
    "rabbit",
    "panda",
    "penguin",
    "fox",
    "owl",
    "frog",
    "koala",
    "chick",
    "hamster",
)


@dataclass(frozen=True)
class AccessoryRule:
    key: str
    # 使えるようになる条件。None なら最初から使える。
    # "vocabulary" は単語帳の単語数、"known" は覚えた単語数で数える。
    requirement_kind: str | None
    requirement_count: int


# 小物と、使えるようになる条件（ごほうび）。数はオーナーとモックで決めた。
# 条件は今ある数で判定する。新しい記録を増やさないため、覚えた数が減って条件を下回ると、また使えなくなる。
ACCESSORY_RULES = (
    AccessoryRule("ribbon", None, 0),
    AccessoryRule("glasses", "vocabulary", 30),
    AccessoryRule("headphones", "known", 50),
    AccessoryRule("beret", "known", 100),
    AccessoryRule("scarf", "known", 200),
    AccessoryRule("crown", "known", 500),
)
_RULES_BY_KEY = {rule.key: rule for rule in ACCESSORY_RULES}


class InvalidAvatar(Exception):
    """保存できないアイコンのとき。message は利用者向けの日本語。"""


@dataclass(frozen=True)
class AccessoryState:
    key: str
    unlocked: bool
    requirement_kind: str | None
    requirement_count: int


def accessory_states(stats: ProfileStats) -> list[AccessoryState]:
    return [
        AccessoryState(
            key=rule.key,
            unlocked=_is_unlocked(rule, stats),
            requirement_kind=rule.requirement_kind,
            requirement_count=rule.requirement_count,
        )
        for rule in ACCESSORY_RULES
    ]


def effective_accessory(user: User, stats: ProfileStats) -> str | None:
    """今つけて見せる小物。条件を下回った小物は、保存してあっても見せない（外れたことにする）。"""
    rule = _RULES_BY_KEY.get(user.avatar_accessory or "")
    if rule is None or not _is_unlocked(rule, stats):
        return None
    return rule.key


def update_avatar(
    session: Session,
    user: User,
    animal: str | None,
    accessory: str | None,
    today: date,
) -> User:
    """動物と小物を保存する。どちらも None なら、選んでいない（頭文字の丸）に戻す。

    用意していない名前と、まだ使えない小物は InvalidAvatar。使えるかは、保存するときの今の数で確かめる。
    """
    if animal is not None and animal not in AVATAR_ANIMALS:
        raise InvalidAvatar("用意していない動物です。")
    if accessory is not None:
        rule = _RULES_BY_KEY.get(accessory)
        if rule is None:
            raise InvalidAvatar("用意していない小物です。")
        if not _is_unlocked(rule, get_stats(session, user.id, today)):
            raise InvalidAvatar("この小物はまだ使えません。")
    user.avatar_animal = animal
    user.avatar_accessory = accessory
    session.flush()
    return user


def _is_unlocked(rule: AccessoryRule, stats: ProfileStats) -> bool:
    if rule.requirement_kind is None:
        return True
    have = stats.vocabulary_count if rule.requirement_kind == "vocabulary" else stats.known_count
    return have >= rule.requirement_count
