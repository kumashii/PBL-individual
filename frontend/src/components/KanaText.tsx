"use client";

import { type ReactNode, useCallback, useLayoutEffect, useRef, useState } from "react";

import type { KatakanaChunk } from "@/lib/api";
import { placeKanaLabels, splitByChunks, splitKanaByLines } from "@/lib/katakana";

type Props = {
  text: string;
  chunks: KatakanaChunk[];
  /** 英語の一部（空白で区切った 1 語）を描く。単語ボタンは CueList と同じものを使う。 */
  renderWords: (text: string) => ReactNode;
};

type Label = { key: string; chunkIndex: number; text: string; x: number; y: number; scale: number };

// 読みと読みのあいだに空ける幅（px）。
const LABEL_GAP = 6;

/**
 * 英文の上にカタカナの読みを振る（issue #49、#57）。
 * <ruby> を使わず、英文は読みが無いときと同じ並びのまま出し、読みは英文に重ねた別の層に置く。
 * <ruby> は読みが英語より長いと英語のほうを押し広げ、字の間隔や行の高さが崩れるため。
 * 描いたあとに各まとまりが画面のどの行のどこにあるかを測って、その上に読みを置く。幅が変わったら測り直す。
 */
export function KanaText({ text, chunks, renderWords }: Props) {
  const textRef = useRef<HTMLParagraphElement>(null);
  const probeRef = useRef<HTMLSpanElement>(null);
  const [labels, setLabels] = useState<Label[]>([]);
  const [hoveredChunk, setHoveredChunk] = useState<number | null>(null);

  const segments = splitByChunks(text, chunks);

  const layout = useCallback(() => {
    const paragraph = textRef.current;
    const probe = probeRef.current;
    if (paragraph === null || probe === null) {
      return;
    }
    setLabels(measureLabels(paragraph, probe));
  }, []);

  useLayoutEffect(() => {
    layout();
    const paragraph = textRef.current;
    // jsdom（自動テスト）や古いブラウザには ResizeObserver が無い。そのときは最初の 1 回だけ置く。
    if (paragraph === null || typeof ResizeObserver === "undefined") {
      return;
    }
    // 画面を離れたあと（アンマウント後）に、字体の読み込みの完了で置き直さないようにする。
    let active = true;
    const observer = new ResizeObserver(() => layout());
    observer.observe(paragraph);
    // 字体の読み込みが終わると字の幅が変わるので、置き直す。
    document.fonts?.ready
      .then(() => {
        if (active) {
          layout();
        }
      })
      .catch(() => undefined);
    return () => {
      active = false;
      observer.disconnect();
    };
  }, [layout, text, chunks]);

  return (
    <p className="cue-text kana-text" ref={textRef}>
      {segments.map((segment, segmentIndex) =>
        segment.kana ? (
          <span
            key={segmentIndex}
            className={`kana-chunk${hoveredChunk === segmentIndex ? " is-hot" : ""}`}
            data-chunk-index={segmentIndex}
            data-kana={segment.kana}
            onMouseEnter={() => setHoveredChunk(segmentIndex)}
            onMouseLeave={() => setHoveredChunk(null)}
          >
            {splitBySpaces(segment.text).map((part, partIndex) =>
              part.isSpace ? (
                part.text
              ) : (
                <span key={partIndex} className="kana-word">
                  {renderWords(part.text)}
                </span>
              ),
            )}
          </span>
        ) : (
          <span key={segmentIndex}>{renderWords(segment.text)}</span>
        ),
      )}
      {/* 読みの文字の大きさと字体を知るための見えない見本。幅の計算に使う。 */}
      <span className="kana-label kana-probe" ref={probeRef} aria-hidden="true">
        ア
      </span>
      {labels.map((label) => (
        <span
          key={label.key}
          className={`kana-label${hoveredChunk === label.chunkIndex ? " is-hot" : ""}`}
          // 読みは英文と同じ内容の言い換えなので、読み上げでは重ねて読まない。
          aria-hidden="true"
          style={{ transform: `translate(${label.x}px, ${label.y}px) scaleX(${label.scale})` }}
        >
          {label.text}
        </span>
      ))}
    </p>
  );
}

function splitBySpaces(text: string): { text: string; isSpace: boolean }[] {
  return text
    .split(/(\s+)/)
    .filter((part) => part !== "")
    .map((part) => ({ text: part, isSpace: /^\s+$/.test(part) }));
}

type Piece = { key: string; chunkIndex: number; text: string; left: number; right: number; top: number };

function measureLabels(paragraph: HTMLElement, probe: HTMLElement): Label[] {
  const base = paragraph.getBoundingClientRect();
  const lineWidth = paragraph.clientWidth;
  if (lineWidth === 0) {
    return [];
  }
  const measure = makeTextMeasurer(probe);
  const pieces: Piece[] = [];

  paragraph.querySelectorAll<HTMLElement>(".kana-chunk").forEach((chunk) => {
    const chunkIndex = Number(chunk.dataset.chunkIndex);
    const kana = chunk.dataset.kana ?? "";
    // まとまりの中の語を、画面の行ごとにまとめる。
    const lines: { top: number; left: number; right: number; words: number }[] = [];
    chunk.querySelectorAll<HTMLElement>(".kana-word").forEach((word) => {
      const rect = word.getBoundingClientRect();
      const top = rect.top - base.top;
      const last = lines[lines.length - 1];
      if (last !== undefined && Math.abs(last.top - top) < rect.height / 2) {
        last.right = rect.right - base.left;
        last.words += 1;
      } else {
        lines.push({ top, left: rect.left - base.left, right: rect.right - base.left, words: 1 });
      }
    });
    const texts = splitKanaByLines(kana, lines.map((line) => line.words));
    lines.forEach((line, lineIndex) => {
      if (texts[lineIndex]) {
        pieces.push({
          key: `${chunkIndex}-${lineIndex}`,
          chunkIndex,
          text: texts[lineIndex],
          left: line.left,
          right: line.right,
          top: line.top,
        });
      }
    });
  });

  // 画面の行ごとに、重ならないように並べる。
  const labelHeight = probe.getBoundingClientRect().height;
  const rows = new Map<number, Piece[]>();
  for (const piece of pieces) {
    const rowKey = Math.round(piece.top);
    const row = [...rows.keys()].find((key) => Math.abs(key - rowKey) < labelHeight) ?? rowKey;
    rows.set(row, [...(rows.get(row) ?? []), piece]);
  }
  const labels: Label[] = [];
  for (const row of rows.values()) {
    row.sort((a, b) => a.left - b.left);
    const { scale, placements } = placeKanaLabels(
      row.map((piece) => ({ left: piece.left, right: piece.right, width: measure(piece.text) })),
      lineWidth,
      LABEL_GAP,
    );
    row.forEach((piece, index) => {
      labels.push({
        key: piece.key,
        chunkIndex: piece.chunkIndex,
        text: piece.text,
        x: placements[index].x,
        // 英語のすぐ上に、少しすき間を空けて置く。
        y: piece.top - labelHeight - 1,
        scale,
      });
    });
  }
  return labels;
}

function makeTextMeasurer(probe: HTMLElement): (text: string) => number {
  const style = getComputedStyle(probe);
  const context = document.createElement("canvas").getContext("2d");
  return (text: string) => {
    if (context === null) {
      return text.length * parseFloat(style.fontSize);
    }
    context.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    return context.measureText(text).width;
  };
}
