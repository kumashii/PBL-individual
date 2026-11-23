import type { VocabularyItem } from "@/lib/api";

/**
 * 復習で出すカードの順番を決める（issue #45）。
 * まだ覚えていない単語（「まだ」と、一度も答えていない単語）だけをシャッフルして出す。
 * 全部「覚えた」なら、全部をシャッフルして出す（復習する単語が無くならないようにするため）。
 * 間隔をあけて出し直す仕組み（間隔反復）は入れない（オーナーと決めた。締め切り前には重いため）。
 */
export function buildDeck(items: VocabularyItem[], random: () => number = Math.random): VocabularyItem[] {
  const notKnown = items.filter((item) => item.review_status !== "known");
  return shuffle(notKnown.length > 0 ? notKnown : items, random);
}

/** フィッシャー–イェーツのシャッフル。元の配列は変えない。random はテストで固定できるように渡せる。 */
export function shuffle<T>(values: T[], random: () => number = Math.random): T[] {
  const result = [...values];
  for (let i = result.length - 1; i > 0; i -= 1) {
    const j = Math.floor(random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}

export type SentencePart = { text: string; isWord: boolean };

/**
 * 出てきたセリフを、復習している単語とそれ以外に分ける。カードの表で単語を目立たせるため。
 * 大文字・小文字と、’ と ' の違いは区別しない。単語の途中（cat と category）には当てない。
 */
export function splitSentence(sentence: string, word: string): SentencePart[] {
  const normalizedWord = word.replace(/’/g, "'");
  if (!normalizedWord) {
    return [{ text: sentence, isWord: false }];
  }
  const escaped = normalizedWord.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/'/g, "['’]");
  const pattern = new RegExp(`(?<![A-Za-z'’])(${escaped})(?![A-Za-z])`, "gi");
  const parts: SentencePart[] = [];
  let last = 0;
  for (const match of sentence.matchAll(pattern)) {
    const start = match.index ?? 0;
    if (start > last) {
      parts.push({ text: sentence.slice(last, start), isWord: false });
    }
    parts.push({ text: match[0], isWord: true });
    last = start + match[0].length;
  }
  if (last < sentence.length) {
    parts.push({ text: sentence.slice(last), isWord: false });
  }
  return parts;
}
