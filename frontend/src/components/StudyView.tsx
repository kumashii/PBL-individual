"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { CueList } from "@/components/CueList";
import { useVocabulary } from "@/components/VocabularyProvider";
import { WordPopup, type SaveState, type WordLookup } from "@/components/WordPopup";
import { YoutubePlayer, type YoutubePlayerHandle } from "@/components/YoutubePlayer";
import {
  ApiError,
  generateKatakana,
  generateTranslations,
  getAiUsage,
  getSource,
  listKatakana,
  listTranslations,
  lookupWord,
  saveVocabularyItem,
  type AiUsage,
  type SourceDetail,
  type SubtitleCue,
} from "@/lib/api";
import { useAiLines, useStoredSwitch } from "@/lib/aiLines";
import { findCurrentCueIndex } from "@/lib/cues";
import { formatDefinition, normalizeClickedWord } from "@/lib/dictionary";

// カタカナ（issue #49）と日本語訳（issue #52）のオン・オフをブラウザに覚えさせる。オフのときは AI を呼ばない。
const KATAKANA_STORAGE_KEY = "katakana-on";
const TRANSLATION_STORAGE_KEY = "translation-on";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; source: SourceDetail };

type Props = {
  sourceId: string;
  /** 単語帳から開いたときの字幕行。その行に印を付け、一覧をその行までスクロールする。 */
  targetCueId: string | null;
};

export function StudyView({ sourceId, targetCueId }: Props) {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [positionMs, setPositionMs] = useState(0);
  const playerRef = useRef<YoutubePlayerHandle>(null);
  const [wordLookup, setWordLookup] = useState<WordLookup | null>(null);
  const [wordCue, setWordCue] = useState<SubtitleCue | null>(null);
  const [saveState, setSaveState] = useState<SaveState>({ status: "idle" });
  const vocabulary = useVocabulary();
  // 続けて別の単語を押したとき、先に押した単語の結果が後から届いても表示しないための番号。
  const lookupSeqRef = useRef(0);
  // 閉じたあと、押した単語にフォーカスを戻すため。
  const wordTriggerRef = useRef<HTMLElement | null>(null);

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

  // ---- カタカナの読み（issue #49）と日本語訳（issue #52） ----
  const [kanaOn, toggleKana] = useStoredSwitch(KATAKANA_STORAGE_KEY);
  const [translationOn, toggleTranslation] = useStoredSwitch(TRANSLATION_STORAGE_KEY);
  const [aiUsage, setAiUsage] = useState<AiUsage | null>(null);
  // 頼む順番を決めるときの今の行。頼む流れを今の行が変わるたびにやり直さないよう、ref で持つ。
  const currentIndexRef = useRef(currentIndex);
  currentIndexRef.current = currentIndex;

  const refreshAiUsage = useCallback(() => {
    getAiUsage()
      .then(setAiUsage)
      .catch(() => {
        // 回数が読めなくても、読みや訳は出せる。表示だけ省く。
      });
  }, []);

  const cues = source?.cues ?? null;
  const kana = useAiLines({
    enabled: kanaOn,
    sourceId,
    cues,
    currentIndexRef,
    list: listKatakana,
    generate: generateKatakana,
    describeError: describeKanaError,
    waitingMessage: "AI が混み合っているので、少し待ってから続きの読みを作ります。",
    onUsed: refreshAiUsage,
  });
  const translation = useAiLines({
    enabled: translationOn,
    sourceId,
    cues,
    currentIndexRef,
    list: listTranslations,
    generate: generateTranslations,
    describeError: describeTranslationError,
    waitingMessage: "AI が混み合っているので、少し待ってから続きの訳を作ります。",
    onUsed: refreshAiUsage,
  });

  const onSeek = useCallback((cue: SubtitleCue) => {
    playerRef.current?.seekTo(cue.start_ms);
  }, []);

  const onWordClick = useCallback((word: string, cue: SubtitleCue) => {
    const seq = lookupSeqRef.current + 1;
    lookupSeqRef.current = seq;
    wordTriggerRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setWordCue(cue);
    setSaveState({ status: "idle" });
    setWordLookup({ status: "loading", word });
    lookupWord(word)
      .then((entry) => {
        if (lookupSeqRef.current === seq) {
          setWordLookup({ status: "ready", word, entry });
        }
      })
      .catch((error: unknown) => {
        if (lookupSeqRef.current === seq) {
          setWordLookup({ status: "error", word, message: describeLookupError(error) });
        }
      });
  }, []);

  // 保存する単語は、辞書で引けた見出し（nobody's → nobody）。引けなかったときは押した語。
  const wordToSave =
    wordLookup === null
      ? null
      : wordLookup.status === "ready"
        ? wordLookup.entry.word
        : normalizeClickedWord(wordLookup.word);

  const alreadySaved =
    wordToSave !== null &&
    wordCue !== null &&
    vocabulary.items.some((item) => item.word === wordToSave && item.cue_id === wordCue.id);

  async function onSaveWord() {
    if (wordLookup === null || wordCue === null || wordToSave === null || wordLookup.status === "loading") {
      return;
    }
    const seq = lookupSeqRef.current;
    const entry = wordLookup.status === "ready" ? wordLookup.entry : null;
    setSaveState({ status: "saving" });
    try {
      const { created } = await saveVocabularyItem({
        word: wordToSave,
        definition: entry ? formatDefinition(entry) : null,
        pronunciation: entry?.pronunciation ?? null,
        source_sentence: wordCue.text,
        source_id: sourceId,
        cue_id: wordCue.id,
      });
      await vocabulary.refresh();
      if (lookupSeqRef.current === seq) {
        setSaveState({
          status: "done",
          message: created ? "単語帳に保存しました。" : "この単語は、このセリフでもう保存してあります。",
        });
      }
    } catch (error: unknown) {
      if (lookupSeqRef.current === seq) {
        setSaveState({ status: "error", message: describeSaveError(error) });
      }
    }
  }

  const onClosePopup = useCallback(() => {
    lookupSeqRef.current += 1;
    setWordLookup(null);
    setWordCue(null);
    setSaveState({ status: "idle" });
    wordTriggerRef.current?.focus();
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
  const targetIndex =
    targetCueId === null ? null : loaded.cues.findIndex((cue) => cue.id === targetCueId);
  return (
    <>
      <div className="study-heading">
        {/* 学習画面ではメニューを畳んで使うことが多いので、トップへの戻り道を見出しの横にも置く（issue #48）。 */}
        <Link href="/" className="study-back">
          ← トップに戻る
        </Link>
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
          <div className="cue-panel-head">
            <h2 id="cue-list-title">字幕（{loaded.cues.length}行）</h2>
            <div className="ai-switches">
              <button type="button" className="kana-switch" role="switch" aria-checked={kanaOn} onClick={toggleKana}>
                <span className="kana-switch-track" aria-hidden="true">
                  <span className="kana-switch-knob" />
                </span>
                カタカナ
              </button>
              <button
                type="button"
                className="kana-switch"
                role="switch"
                aria-checked={translationOn}
                onClick={toggleTranslation}
              >
                <span className="kana-switch-track" aria-hidden="true">
                  <span className="kana-switch-knob" />
                </span>
                日本語訳
              </button>
            </div>
          </div>
          {kanaOn || translationOn ? (
            <p className="kana-note">
              {describeAiNote(kanaOn, translationOn)}
              {aiUsage ? `　今日の AI 使用: ${aiUsage.used} / ${aiUsage.limit} 回` : null}
            </p>
          ) : null}
          {kanaOn && kana.notice ? (
            <p className="notice notice-error" role="alert">
              {kana.notice}
            </p>
          ) : null}
          {translationOn && translation.notice ? (
            <p className="notice notice-error" role="alert">
              {translation.notice}
            </p>
          ) : null}
          <p className="hint">
            {videoId !== null
              ? "行を押すと、そのセリフから再生します。単語を押すと、意味が出ます。"
              : "単語を押すと、意味が出ます。"}
          </p>
          <CueList
            cues={loaded.cues}
            currentIndex={currentIndex}
            targetIndex={targetIndex !== null && targetIndex >= 0 ? targetIndex : null}
            onSeek={videoId !== null ? onSeek : undefined}
            onWordClick={onWordClick}
            showKana={kanaOn}
            readings={kana.items}
            pendingIds={kana.pendingIds}
            showTranslation={translationOn}
            translations={translation.items}
            translationPendingIds={translation.pendingIds}
          />
        </section>
      </div>
      {wordLookup !== null && wordCue !== null ? (
        <WordPopup
          lookup={wordLookup}
          cueText={wordCue.text}
          alreadySaved={alreadySaved}
          saveState={saveState}
          onSave={() => void onSaveWord()}
          onClose={onClosePopup}
        />
      ) : null}
    </>
  );
}

function describeKanaError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "AI_QUOTA_EXCEEDED" || error.code === "EXTERNAL_API_ERROR") {
      // バックエンドの文（上限に達した・つながらない）をそのまま出す。
      return error.message;
    }
    if (error.code === "NETWORK_ERROR") {
      return "サーバーに接続できませんでした。カタカナの読みを作れません。";
    }
  }
  return "カタカナの読みを作れませんでした。時間をおいて、もう一度オンにしてください。";
}

function describeTranslationError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "AI_QUOTA_EXCEEDED" || error.code === "EXTERNAL_API_ERROR") {
      // バックエンドの文（上限に達した・つながらない）をそのまま出す。
      return error.message;
    }
    if (error.code === "NETWORK_ERROR") {
      return "サーバーに接続できませんでした。日本語訳を作れません。";
    }
  }
  return "日本語訳を作れませんでした。時間をおいて、もう一度オンにしてください。";
}

// AI の読みや訳は目安であることを、オンにしているものに合わせて一言出す。
function describeAiNote(kanaOn: boolean, translationOn: boolean): string {
  if (kanaOn && translationOn) {
    return "読みと訳は AI が作った目安です。ときどき誤りが混ざります。";
  }
  if (kanaOn) {
    return "AI が作った、ネイティブの話し方に近い読みの目安です。ときどき誤りが混ざります。";
  }
  return "訳は AI が作った目安です。ときどき誤りが混ざります。";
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

// 辞書のエラーは、バックエンドが原因ごとの日本語（見つからない、辞書につながらない）を返すので、基本はそれを出す。
function describeLookupError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "NETWORK_ERROR") {
      return "サーバーに接続できませんでした。アプリが起動しているか確認してください。";
    }
    if (error.message && error.status < 500) {
      return error.message;
    }
    if (error.code === "EXTERNAL_API_ERROR" && error.message) {
      return error.message;
    }
  }
  return "意味を調べられませんでした。しばらくしてから、もう一度試してください。";
}

function describeSaveError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "NETWORK_ERROR") {
      return "サーバーに接続できませんでした。アプリが起動しているか確認してください。";
    }
    if (error.message && error.status < 500) {
      return error.message;
    }
  }
  return "単語帳に保存できませんでした。しばらくしてから、もう一度試してください。";
}
