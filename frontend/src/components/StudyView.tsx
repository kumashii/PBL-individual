"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { CueList } from "@/components/CueList";
import { YoutubePlayer, type YoutubePlayerHandle } from "@/components/YoutubePlayer";
import { ApiError, getSource, type SourceDetail, type SubtitleCue } from "@/lib/api";
import { findCurrentCueIndex } from "@/lib/cues";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; source: SourceDetail };

export function StudyView({ sourceId }: { sourceId: string }) {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [positionMs, setPositionMs] = useState(0);
  const playerRef = useRef<YoutubePlayerHandle>(null);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    getSource(sourceId)
      .then((source) => {
        if (!cancelled) {
          setState({ status: "ready", source });
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setState({ status: "error", message: describeLoadError(error) });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [sourceId]);

  const source = state.status === "ready" ? state.source : null;
  const videoId = source?.youtube_video_id ?? null;

  const currentIndex = useMemo(
    () => (source !== null && videoId !== null ? findCurrentCueIndex(source.cues, positionMs) : null),
    [source, videoId, positionMs],
  );

  const onSeek = useCallback((cue: SubtitleCue) => {
    playerRef.current?.seekTo(cue.start_ms);
  }, []);

  if (state.status === "loading") {
    return <p className="muted">読み込み中です。</p>;
  }
  if (state.status === "error") {
    return (
      <div className="card">
        <p className="notice notice-error" role="alert">
          {state.message}
        </p>
        <p>
          <Link href="/">トップに戻る</Link>
        </p>
      </div>
    );
  }

  const { source: loaded } = state;
  return (
    <>
      <div className="study-heading">
        <span className={`badge badge-${loaded.source_type}`}>
          {loaded.source_type === "youtube" ? "YouTube" : "ファイル"}
        </span>
        <h2 className="study-title">{loaded.title ?? "（無題）"}</h2>
      </div>
      <div className={videoId !== null ? "study-layout" : "study-layout is-cues-only"}>
        {videoId !== null ? (
          <YoutubePlayer ref={playerRef} videoId={videoId} onTimeChange={setPositionMs} />
        ) : null}
        <section className="card cue-panel" aria-labelledby="cue-list-title">
          <h2 id="cue-list-title">字幕（{loaded.cues.length}行）</h2>
          {videoId !== null ? (
            <p className="hint">行を押すと、そのセリフから再生します。</p>
          ) : null}
          <CueList
            cues={loaded.cues}
            currentIndex={currentIndex}
            onSeek={videoId !== null ? onSeek : undefined}
          />
        </section>
      </div>
    </>
  );
}

function describeLoadError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "NOT_FOUND" || error.code === "INVALID_REQUEST") {
      return "この字幕は見つかりませんでした。削除されたか、URL が間違っている可能性があります。";
    }
    if (error.code === "NETWORK_ERROR") {
      return "サーバーに接続できませんでした。アプリが起動しているか確認して、ページを再読み込みしてください。";
    }
  }
  return "字幕を読み込めませんでした。しばらくしてから、ページを再読み込みしてください。";
}
