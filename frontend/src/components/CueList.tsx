"use client";

import { useEffect, useRef } from "react";

import type { SubtitleCue } from "@/lib/api";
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
};

export function CueList({ cues, currentIndex, targetIndex = null, onSeek, onWordClick }: Props) {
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
    <ol className="cue-list" ref={listRef}>
      {cues.map((cue, index) => {
        const isCurrent = index === currentIndex;
        const time = formatCueTime(cue.start_ms);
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
            <p className="cue-text">
              {splitCueText(cue.text).map((token, tokenIndex) =>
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
              )}
            </p>
          </li>
        );
      })}
    </ol>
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
