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
