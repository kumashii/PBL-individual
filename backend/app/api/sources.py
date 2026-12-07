import logging
import re
import uuid

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.errors import ApiError
from app.database import get_session
from app.models import Source, SubtitleCue, User
from app.schemas import (
    SourceCreate,
    SourceDeleted,
    SourceDetail,
    SourceImportResult,
    SourceList,
    SourceRead,
    YoutubeSourceCreate,
)
from app.services import sources as sources_service
from app.services import subtitle_parser, youtube_transcript
from app.services.subtitle_parser import ParsedCue

router = APIRouter()
logger = logging.getLogger("sources")

PROVISIONAL_SOURCE_TYPE = "file"
TITLE_MAX_LENGTH = 500
SUBTITLE_FILE_MAX_BYTES = 2 * 1024 * 1024


def normalize_title(title: str) -> str:
    stripped = title.strip()
    if not stripped:
        raise ApiError(400, "INVALID_REQUEST", "表示名を入力してください。")
    if len(stripped) > TITLE_MAX_LENGTH:
        raise ApiError(
            400,
            "INVALID_REQUEST",
            "表示名は500文字以内にしてください。",
        )
    return stripped


@router.get("/sources", response_model=SourceList)
def list_sources(
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> SourceList:
    rows = sources_service.list_sources(session, user.id)
    return SourceList(items=[SourceRead.model_validate(row) for row in rows])


@router.post("/sources", status_code=201, response_model=SourceRead)
def create_source(
    payload: SourceCreate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> Source:
    title = normalize_title(payload.title)
    source = Source(
        user_id=user.id,
        source_type=PROVISIONAL_SOURCE_TYPE,
        title=title,
        language="en",
    )
    session.add(source)
    session.commit()
    session.refresh(source)
    logger.info("source created: id=%s", source.id)
    return source


# 字幕の取り込み（FR-001 / FR-002）と取得


@router.post("/sources/youtube", status_code=201, response_model=SourceImportResult)
def import_youtube_source(
    payload: YoutubeSourceCreate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> SourceImportResult:
    try:
        video_id = youtube_transcript.normalize_video_id(payload.url, payload.video_id)
    except youtube_transcript.InvalidYoutubeInput as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    try:
        cues = youtube_transcript.fetch_english_transcript(video_id)
    except youtube_transcript.TranscriptUnavailable as exc:
        raise ApiError(422, "YOUTUBE_TRANSCRIPT_UNAVAILABLE", str(exc)) from exc

    title = youtube_transcript.fetch_video_title(video_id) or video_id
    source = Source(
        user_id=user.id,
        source_type="youtube",
        title=title,
        youtube_video_id=video_id,
        language="en",
    )
    return _save_with_cues(session, source, cues)


@router.post("/sources/files", status_code=201, response_model=SourceImportResult)
def import_subtitle_file(
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> SourceImportResult:
    filename = _base_filename(file.filename)
    try:
        subtitle_parser.subtitle_format(filename)
    except subtitle_parser.UnsupportedSubtitleFormat as exc:
        raise ApiError(
            400,
            "UNSUPPORTED_SUBTITLE_FORMAT",
            "対応していない形式です。.srt または .vtt のファイルを選んでください。",
        ) from exc

    data = file.file.read(SUBTITLE_FILE_MAX_BYTES + 1)
    if len(data) > SUBTITLE_FILE_MAX_BYTES:
        raise ApiError(
            413,
            "FILE_TOO_LARGE",
            "ファイルが大きすぎます。2MB 以下のファイルを選んでください。",
        )

    try:
        cues = subtitle_parser.parse_subtitle_file(filename, data)
    except subtitle_parser.SubtitleParseError as exc:
        raise ApiError(400, "INVALID_REQUEST", str(exc)) from exc

    source = Source(
        user_id=user.id,
        source_type="file",
        title=filename,
        original_filename=filename,
        language="en",
    )
    return _save_with_cues(session, source, cues)


@router.get("/sources/{source_id}", response_model=SourceDetail)
def get_source(
    source_id: uuid.UUID,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> SourceDetail:
    source = sources_service.find_source(session, user.id, source_id)
    if source is None:
        raise ApiError(404, "NOT_FOUND", "指定されたソースが見つかりません。")
    return SourceDetail.model_validate(source)


# E2E（issue #40）で取り込んだ字幕を、最後に片付けるために足した。画面にはまだ削除のボタンを置いていない。
@router.delete("/sources/{source_id}", response_model=SourceDeleted)
def delete_source(
    source_id: uuid.UUID,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> SourceDeleted:
    if not sources_service.delete_source(session, user.id, source_id):
        raise ApiError(404, "NOT_FOUND", "指定されたソースが見つかりません。")
    session.commit()
    logger.info("source deleted: id=%s", source_id)
    return SourceDeleted(status="deleted", id=source_id)


def _save_with_cues(
    session: Session,
    source: Source,
    cues: list[ParsedCue],
) -> SourceImportResult:
    source.cues = [
        SubtitleCue(
            cue_index=index,
            start_ms=cue.start_ms,
            end_ms=cue.end_ms,
            text=cue.text,
        )
        for index, cue in enumerate(cues)
    ]
    session.add(source)
    session.commit()
    session.refresh(source)
    logger.info(
        "source imported: id=%s source_type=%s cue_count=%d",
        source.id,
        source.source_type,
        len(cues),
    )
    return SourceImportResult(
        **SourceRead.model_validate(source).model_dump(),
        cue_count=len(cues),
    )


def _base_filename(raw: str | None) -> str:
    """パスの部分を除いたファイル名。長すぎる場合は列の長さに切る。"""
    name = re.split(r"[\\/]", raw or "")[-1].strip()
    return name[:TITLE_MAX_LENGTH]
