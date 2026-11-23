"use client";

import { useEffect, useRef } from "react";

import type { DictionaryEntry } from "@/lib/api";
import { normalizeClickedWord, partOfSpeechLabel } from "@/lib/dictionary";

export type WordLookup =
  | { status: "loading"; word: string }
  | { status: "error"; word: string; message: string }
  | { status: "ready"; word: string; entry: DictionaryEntry };

export type SaveState =
  | { status: "idle" }
  | { status: "saving" }
  | { status: "done"; message: string }
  | { status: "error"; message: string };

type Props = {
  lookup: WordLookup;
  /** その単語が出てきたセリフ。単語帳に一緒に残す。 */
  cueText: string;
  /** 同じ字幕行の同じ単語が、もう単語帳にあるか。 */
  alreadySaved: boolean;
  saveState: SaveState;
  onSave: () => void;
  onClose: () => void;
};

export function WordPopup({ lookup, cueText, alreadySaved, saveState, onSave, onClose }: Props) {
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
      {lookup.status === "ready" && lookup.entry.word !== normalizeClickedWord(lookup.word) ? (
        <p className="hint">「{lookup.word}」は辞書にないため、「{lookup.entry.word}」の意味を出しています。</p>
      ) : null}

      <div className="word-popup-body" aria-live="polite">
        {lookup.status === "loading" ? <p className="muted">意味を調べています…</p> : null}
        {lookup.status === "error" ? (
          <p className="notice notice-error" role="alert">
            {lookup.message}
          </p>
        ) : null}
        {lookup.status === "ready" && lookup.entry.japanese_meanings.length > 0 && lookup.entry.base_form ? (
          // 変化形を元の形で引いたときは、何の意味を出しているかを先に示す（issue #43）。
          // 元の形を太字にする。学習者が、辞書で引くときの形（fail）を覚えられるようにするため。
          <p className="word-popup-inflection">
            <strong>{lookup.entry.base_form}</strong> の{lookup.entry.inflection}
          </p>
        ) : null}
        {lookup.status === "ready" && lookup.entry.japanese_meanings.length > 0 ? (
          // 日本語の意味があれば、それだけを出す。英英の語釈は出さない（issue #34 でオーナーが決めた）。
          <ol className="japanese-meanings">
            {lookup.entry.japanese_meanings.map((meaning, index) => (
              <li key={index}>{meaning}</li>
            ))}
          </ol>
        ) : null}
        {lookup.status === "ready" && lookup.entry.japanese_meanings.length === 0 ? (
          <p className="hint">日本語の意味は見つかりませんでした。英語の説明を出しています。</p>
        ) : null}
        {lookup.status === "ready" && lookup.entry.japanese_meanings.length === 0 ? (
          <dl className="meanings">
            {lookup.entry.meanings.map((meaning, index) => (
              <div key={`${meaning.part_of_speech}-${index}`} className="meaning">
                <dt className="meaning-part">
                  {partOfSpeechLabel(meaning.part_of_speech)}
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

      {saveState.status === "done" || saveState.status === "error" ? (
        <p
          className={`notice ${saveState.status === "done" ? "notice-success" : "notice-error"}`}
          role={saveState.status === "error" ? "alert" : "status"}
        >
          {saveState.message}
        </p>
      ) : null}

      <div className="word-popup-actions">
        {/* 意味を調べている間は押せない。意味が出る前に保存すると、意味のない 1 件になってしまうため。
            辞書に無い単語や辞書の障害のときは、意味なしで保存できる（要件 FR-005「意味（取得できた場合）」）。 */}
        <button
          type="button"
          className="button-primary"
          onClick={onSave}
          disabled={alreadySaved || lookup.status === "loading" || saveState.status === "saving"}
        >
          {alreadySaved ? "保存済み" : saveState.status === "saving" ? "保存中…" : "単語帳に保存"}
        </button>
        <button type="button" className="button-secondary" onClick={onClose} ref={closeRef}>
          閉じる
        </button>
      </div>
    </section>
  );
}
