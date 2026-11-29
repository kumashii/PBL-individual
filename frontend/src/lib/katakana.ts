import type { KatakanaChunk } from "@/lib/api";

/** 字幕の本文の一部。kana があれば、その上に読みを振る。 */
export type KanaSegment = { text: string; kana: string | null };

/**
 * 本文を、読みの付く部分と付かない部分に切り分ける。読みの位置はバックエンドが本文に合わせて出している。
 * 位置が本文と合わない読み（重なる・はみ出す）は捨て、本文はそのまま全部出す（本文を欠かさないため）。
 */
export function splitByChunks(text: string, chunks: KatakanaChunk[]): KanaSegment[] {
  const sorted = [...chunks].sort((a, b) => a.start - b.start);
  const segments: KanaSegment[] = [];
  let cursor = 0;
  for (const chunk of sorted) {
    if (chunk.start < cursor || chunk.end > text.length || chunk.end <= chunk.start || !chunk.kana) {
      continue;
    }
    if (chunk.start > cursor) {
      segments.push({ text: text.slice(cursor, chunk.start), kana: null });
    }
    segments.push({ text: text.slice(chunk.start, chunk.end), kana: chunk.kana });
    cursor = chunk.end;
  }
  if (cursor < text.length) {
    segments.push({ text: text.slice(cursor), kana: null });
  }
  return segments;
}

/** 画面の 1 行の上に置く読み 1 つ。left/right は下の英語の左端・右端、width は読みの幅（いずれも px）。 */
export type KanaLabelInput = { left: number; right: number; width: number };

/** 読みを置く位置。x は左端（px）。 */
export type KanaLabelPlacement = { x: number };

/**
 * 画面の 1 行に並ぶ読みの置き場所を決める（issue #57）。
 * 英文の幅は変えずに読みのほうを動かす。まず各読みを英語の真ん中に置き、隣と重なれば右へ押し、
 * 行の右端を越えれば左へ戻す。行に入りきらないときは、その行の読みをまとめて横に詰める（scale < 1）。
 * 呼ぶ側は、items を左から順に並べて渡す。
 */
export function placeKanaLabels(
  items: KanaLabelInput[],
  lineWidth: number,
  gap: number,
): { scale: number; placements: KanaLabelPlacement[] } {
  if (items.length === 0) {
    return { scale: 1, placements: [] };
  }
  const total = items.reduce((sum, item) => sum + item.width, 0) + gap * (items.length - 1);
  const scale = total > lineWidth && total > 0 ? lineWidth / total : 1;
  const widths = items.map((item) => item.width * scale);
  const xs = items.map((item, index) => (item.left + item.right) / 2 - widths[index] / 2);
  for (let index = 0; index < xs.length; index += 1) {
    const min = index === 0 ? 0 : xs[index - 1] + widths[index - 1] + gap * scale;
    xs[index] = Math.max(xs[index], min);
  }
  for (let index = xs.length - 1; index >= 0; index -= 1) {
    const max = index === xs.length - 1 ? lineWidth - widths[index] : xs[index + 1] - gap * scale - widths[index];
    xs[index] = Math.min(xs[index], max);
  }
  return { scale, placements: xs.map((x) => ({ x: Math.max(x, 0) })) };
}

/**
 * まとまりが画面の何行かに分かれたとき、読みも行ごとに分ける。wordsPerLine は各行に載った英語の語の数。
 * 読みの区切り（空白）の数が英語の語の数と同じときだけ、語ごとに分ける。合わないときは、分け方が分からないので、
 * 読みを全部、最初の行に出す（読みを欠かさないため）。
 */
export function splitKanaByLines(kana: string, wordsPerLine: number[]): string[] {
  if (wordsPerLine.length <= 1) {
    return [kana];
  }
  const tokens = kana.trim().split(/\s+/);
  const wordCount = wordsPerLine.reduce((sum, count) => sum + count, 0);
  if (tokens.length !== wordCount) {
    return wordsPerLine.map((_, index) => (index === 0 ? kana : ""));
  }
  const lines: string[] = [];
  let cursor = 0;
  for (const count of wordsPerLine) {
    lines.push(tokens.slice(cursor, cursor + count).join(" "));
    cursor += count;
  }
  return lines;
}
