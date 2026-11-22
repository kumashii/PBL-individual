import type { SubtitleCue } from "@/lib/api";

/**
 * 再生位置（ミリ秒）にあたる字幕行の位置を返す。どの行にも入らないとき（行と行の間など）は null。
 * 自動生成の字幕は前後の行の時間が重なることがあるため、当てはまる行のうち、後から始まった行を選ぶ。
 * 新しく話し始めたセリフのほうを、今のセリフとして見せたいため。
 */
export function findCurrentCueIndex(cues: SubtitleCue[], positionMs: number): number | null {
  for (let index = cues.length - 1; index >= 0; index -= 1) {
    const cue = cues[index];
    if (cue.start_ms <= positionMs && positionMs < cue.end_ms) {
      return index;
    }
  }
  return null;
}

/** 字幕の開始時刻を「分:秒」（1 時間を超えたら「時:分:秒」）で表す。 */
export function formatCueTime(ms: number): string {
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const mm = String(minutes).padStart(2, "0");
  const ss = String(seconds).padStart(2, "0");
  return hours > 0 ? `${hours}:${mm}:${ss}` : `${mm}:${ss}`;
}

export type CueToken = { text: string; isWord: boolean };

/**
 * 辞書で引ける語か。数字を含む語（2026、3D など）は押せないようにする。
 * バックエンドの整形（app/services/dictionary.py の normalize_word）と同じ形だけを通す。
 */
export function isLookupWord(text: string): boolean {
  return /^[A-Za-z]+(?:['’][A-Za-z]+)*$/.test(text);
}

// 英字・数字の並びを 1 語とする。I'm や don't のように、間にアポストロフィがあるものも 1 語にまとめる。
const WORD_PATTERN = /([A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*)/;

/**
 * 字幕の本文を、単語とそれ以外（空白や句読点）に分ける。並べ直すと元の本文に戻る。
 * 句読点を単語に含めないのは、クリックした語をそのまま辞書引きに使えるようにするため（設計書 5.4）。
 */
export function splitCueText(text: string): CueToken[] {
  // split に丸かっこ付きの正規表現を渡すと、単語（奇数番目）とその間（偶数番目）が交互に並ぶ。
  return text
    .split(WORD_PATTERN)
    .map((part, index) => ({ text: part, isWord: index % 2 === 1 }))
    .filter((token) => token.text !== "");
}
