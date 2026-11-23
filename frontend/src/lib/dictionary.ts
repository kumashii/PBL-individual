import type { DictionaryEntry } from "@/lib/api";

// 品詞は辞書が英語で返す。よく出るものだけ日本語を添え、ほかは英語のまま出す。
const PART_OF_SPEECH_LABELS: Record<string, string> = {
  noun: "名詞",
  verb: "動詞",
  adjective: "形容詞",
  adverb: "副詞",
  pronoun: "代名詞",
  preposition: "前置詞",
  conjunction: "接続詞",
  interjection: "間投詞",
  determiner: "限定詞",
  article: "冠詞",
};

export function partOfSpeechLabel(partOfSpeech: string | null): string {
  if (partOfSpeech === null) {
    return "（品詞なし）";
  }
  return PART_OF_SPEECH_LABELS[partOfSpeech] ?? partOfSpeech;
}

/**
 * 単語帳に残す意味の文字列を作る。ポップアップに出した分をすべて残す。
 * 日本語の意味があれば、それを 1 件ずつ 1 行にする（英英の語釈は残さない。画面に出していないため）。
 * 無ければ英英の語釈を、品詞ごとに 1 行にし、語釈は「 / 」でつなぐ。例: 「名詞: A greeting. / ...」
 * 単語帳の列は文字列 1 つなので、行で分けておけば、単語帳でも区切りごとに読める。
 * 変化形を元の形で引いたときは、ポップアップと同じく「fail の過去形・過去分詞」を 1 行目に置く（issue #43）。
 */
export function formatDefinition(entry: DictionaryEntry): string | null {
  if (entry.japanese_meanings.length > 0) {
    const inflection = inflectionLabel(entry);
    return [...(inflection ? [inflection] : []), ...entry.japanese_meanings].join("\n");
  }
  const lines = entry.meanings
    .filter((meaning) => meaning.definitions.length > 0)
    .map((meaning) => `${partOfSpeechLabel(meaning.part_of_speech)}: ${meaning.definitions.join(" / ")}`);
  return lines.length > 0 ? lines.join("\n") : null;
}

/** 変化形を元の形で引いたときの説明。例: 「fail の過去形・過去分詞」。そのままの形で引けたら null。 */
export function inflectionLabel(entry: DictionaryEntry): string | null {
  if (!entry.base_form || !entry.inflection) {
    return null;
  }
  return `${entry.base_form} の${entry.inflection}`;
}

/** 押した語を、保存や比較に使う形（小文字、’ を ' に）にする。バックエンドの整形と同じ結果になる。 */
export function normalizeClickedWord(word: string): string {
  return word.toLowerCase().replace(/’/g, "'");
}
