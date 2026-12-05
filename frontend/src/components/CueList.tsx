"use client";

import { useEffect, useRef } from "react";

import { KanaText } from "@/components/KanaText";
import type { KatakanaLine, SubtitleCue, TranslationLine } from "@/lib/api";
import { formatCueTime, isLookupWord, splitCueText } from "@/lib/cues";

type Props = {
  cues: SubtitleCue[];
  /** 今のセリフの位置。動画がないとき、行と行の間のときは null。 */
  currentIndex: number | null;
  /** 単語帳から開いたときの行。印を付け、最初にその行までスクロールする。 */
  targetIndex?: number | null;
  /** 行を押したときに呼ぶ。動画がないファイルの字幕では渡さず、行を押せないようにする。 */
  onSeek?: (cue: SubtitleCue) => void;
  /** 単語を押したときに呼ぶ。 */
  onWordClick: (word: string, cue: SubtitleCue) => void;
  /** カタカナの読みを振るか（issue #49）。 */
  showKana?: boolean;
  /** 行ごとの読み（cue_id → 読み）。まだ無い行は入っていない。 */
  readings?: Map<string, KatakanaLine>;
  /** 読みを作っている途中の行の cue_id。 */
  pendingIds?: Set<string>;
  /** 日本語訳を英文の下に出すか（issue #52）。 */
  showTranslation?: boolean;
  /** 行ごとの訳（cue_id → 訳）。まだ無い行は入っていない。 */
  translations?: Map<string, TranslationLine>;
  /** 訳を作っている途中の行の cue_id。 */
  translationPendingIds?: Set<string>;
  /**
   * AI が混み合って待っているとき、「待っています」を出す行の cue_id（issue #68）。
   * 読みと訳の両方が待っていても、出すのはこの 1 行だけにする。
   */
  waitingCueId?: string | null;
};

export const WAITING_MESSAGE = "AI が混み合っているので、少し待っています…";

export function CueList({
  cues,
  currentIndex,
  targetIndex = null,
  onSeek,
  onWordClick,
  showKana = false,
  readings,
  pendingIds,
  showTranslation = false,
  translations,
  translationPendingIds,
  waitingCueId = null,
}: Props) {
  const listRef = useRef<HTMLOListElement>(null);

  useEffect(() => {
    if (currentIndex !== null) {
      scrollToRow(listRef.current, currentIndex);
    }
  }, [currentIndex]);

  // 単語帳から開いたときは、再生する前でも出典の行が見えるようにする。
  useEffect(() => {
    if (targetIndex !== null) {
      scrollToRow(listRef.current, targetIndex);
    }
  }, [targetIndex]);

  if (cues.length === 0) {
    return <p className="muted">字幕がありません。</p>;
  }

  return (
    <ol className={`cue-list${showKana ? " has-kana" : ""}`} ref={listRef}>
      {cues.map((cue, index) => {
        const isCurrent = index === currentIndex;
        const time = formatCueTime(cue.start_ms);
        const reading = readings?.get(cue.id);
        const translation = translations?.get(cue.id);
        // 待っている行では「作っています…」の代わりに、待っていることを 1 つだけ出す。
        const isWaiting = cue.id === waitingCueId;
        return (
          <li
            key={cue.id}
            className={`cue${isCurrent ? " is-current" : ""}${index === targetIndex ? " is-target" : ""}${onSeek ? " is-seekable" : ""}`}
            aria-current={isCurrent ? "true" : undefined}
            // 行のどこを押しても移動できるようにする。キーボードでは、時刻のボタンから同じ操作ができる
            // （ボタンを Enter で押すと click がこの行まで伝わる）。
            onClick={onSeek ? () => onSeek(cue) : undefined}
          >
            {onSeek ? (
              <button type="button" className="cue-time" aria-label={`${time} から再生`}>
                {time}
              </button>
            ) : (
              <span className="cue-time">{time}</span>
            )}
            <div className="cue-body">
              {showKana && reading?.status === "ok" ? (
                <KanaText
                  text={cue.text}
                  chunks={reading.chunks}
                  renderWords={(part) => renderWords(part, cue, onWordClick)}
                />
              ) : (
                <p className="cue-text">
                  {renderWords(cue.text, cue, onWordClick)}
                  {showKana && reading === undefined && !isWaiting && pendingIds?.has(cue.id) ? (
                    <span className="kana-status">読みを作っています…</span>
                  ) : null}
                  {showKana && reading?.status === "failed" ? (
                    <span className="kana-status">この行の読みは作れませんでした</span>
                  ) : null}
                </p>
              )}
              {isWaiting ? (
                <span className="kana-status" role="status">
                  {WAITING_MESSAGE}
                </span>
              ) : null}
              {showTranslation
                ? renderTranslation(translation, !isWaiting && (translationPendingIds?.has(cue.id) ?? false))
                : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function renderTranslation(translation: TranslationLine | undefined, pending: boolean) {
  if (translation?.status === "ok") {
    return <p className="cue-translation">{translation.text}</p>;
  }
  if (translation?.status === "failed") {
    return <span className="kana-status">この行の訳は作れませんでした</span>;
  }
  if (pending) {
    return <span className="kana-status">訳を作っています…</span>;
  }
  return null;
}

function renderWords(text: string, cue: SubtitleCue, onWordClick: (word: string, cue: SubtitleCue) => void) {
  return splitCueText(text).map((token, tokenIndex) =>
    token.isWord && isLookupWord(token.text) ? (
      <button
        key={tokenIndex}
        type="button"
        className="word"
        onClick={(event) => {
          // 行の click（その位置へ移動）まで伝えない。意味を見たいだけで、再生位置は変えたくないため。
          event.stopPropagation();
          onWordClick(token.text, cue);
        }}
      >
        {token.text}
      </button>
    ) : (
      token.text
    ),
  );
}

function scrollToRow(list: HTMLOListElement | null, index: number) {
  const item = list?.children[index];
  if (list === null || list === undefined || !(item instanceof HTMLElement)) {
    return;
  }
  // 一覧の枠の中だけを動かす。scrollIntoView はページ全体まで動かし、動画が画面の外に出ることがあるため。
  const top = item.offsetTop - list.clientHeight / 3;
  list.scrollTo({ top: Math.max(top, 0), behavior: "smooth" });
}
