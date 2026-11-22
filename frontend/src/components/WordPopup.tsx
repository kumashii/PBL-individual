"use client";

import { useEffect, useRef } from "react";

import type { DictionaryEntry } from "@/lib/api";

export type WordLookup =
  | { status: "loading"; word: string }
  | { status: "error"; word: string; message: string }
  | { status: "ready"; word: string; entry: DictionaryEntry };

type Props = {
  lookup: WordLookup;
  /** その単語が出てきたセリフ。単語帳に保存するときに一緒に残す（#6）。 */
  cueText: string;
  onClose: () => void;
};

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

export function WordPopup({ lookup, cueText, onClose }: Props) {
  const closeRef = useRef<HTMLButtonElement>(null);

  // 開いたら閉じるボタンにフォーカスを移す。キーボードでもすぐ閉じられ、読み上げも始まるようにするため。
  // 別の単語に切り替えたときも移す。
  useEffect(() => {
    closeRef.current?.focus();
  }, [lookup.word]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const shownWord = lookup.status === "ready" ? lookup.entry.word : lookup.word;

  return (
    // 動画と字幕を見たまま読めるように、画面を覆わない下寄せの小窓にする（モーダルにはしない）。
    <section className="word-popup" role="dialog" aria-labelledby="word-popup-title" aria-busy={lookup.status === "loading"}>
      <div className="word-popup-head">
        <h2 id="word-popup-title" className="word-popup-word">
          {shownWord}
        </h2>
        {lookup.status === "ready" && lookup.entry.pronunciation ? (
          <span className="word-popup-pron">{lookup.entry.pronunciation}</span>
        ) : null}
      </div>

      {/* 's を外して引き直したときは、押した語と見出しが違う。何を調べた結果かがわかるようにする。 */}
      {lookup.status === "ready" && lookup.entry.word !== lookup.word.toLowerCase().replace(/’/g, "'") ? (
        <p className="hint">「{lookup.word}」は辞書にないため、「{lookup.entry.word}」の意味を出しています。</p>
      ) : null}

      <div className="word-popup-body" aria-live="polite">
        {lookup.status === "loading" ? <p className="muted">意味を調べています…</p> : null}
        {lookup.status === "error" ? (
          <p className="notice notice-error" role="alert">
            {lookup.message}
          </p>
        ) : null}
        {lookup.status === "ready" ? (
          <dl className="meanings">
            {lookup.entry.meanings.map((meaning, index) => (
              <div key={`${meaning.part_of_speech}-${index}`} className="meaning">
                <dt className="meaning-part">
                  {meaning.part_of_speech
                    ? (PART_OF_SPEECH_LABELS[meaning.part_of_speech] ?? meaning.part_of_speech)
                    : "（品詞なし）"}
                </dt>
                <dd>
                  <ol className="definitions">
                    {meaning.definitions.map((definition, definitionIndex) => (
                      <li key={definitionIndex}>{definition}</li>
                    ))}
                  </ol>
                </dd>
              </div>
            ))}
          </dl>
        ) : null}
        <p className="word-popup-cue muted">出てきたセリフ: {cueText}</p>
      </div>

      <div className="word-popup-actions">
        {/* 保存は #6 でつなぐ。ボタンだけ先に置き、押せないことを文字でも示す。 */}
        <button type="button" className="button-primary" disabled title="単語帳は準備中です">
          単語帳に保存（準備中）
        </button>
        <button type="button" className="button-secondary" onClick={onClose} ref={closeRef}>
          閉じる
        </button>
      </div>
    </section>
  );
}
