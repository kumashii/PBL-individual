"use client";

import { FormEvent, useState } from "react";

type Props = {
  disabled: boolean;
  busy: boolean;
  /** 取り込みに成功したら true を返す。成功したときだけ入力欄を空にする。 */
  onImport: (url: string) => Promise<boolean>;
};

export function YoutubeImportForm({ disabled, busy, onImport }: Props) {
  const [url, setUrl] = useState("");

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (await onImport(url.trim())) {
      setUrl("");
    }
  }

  return (
    <section className="card import-card" aria-labelledby="youtube-import-title">
      <div className="import-card-head">
        <YoutubeMark />
        <h2 id="youtube-import-title">YouTube の動画から</h2>
      </div>
      <form className="import-card-form" onSubmit={onSubmit} aria-busy={busy}>
        {/* 見出しと入力欄の例で分かるので、ラベルは画面に出さず、読み上げにだけ渡す（issue #61）。
            11 文字の動画 ID だけを貼っても、これまでどおり取り込める。 */}
        <label htmlFor="youtube-url" className="visually-hidden">
          YouTube の URL
        </label>
        <input
          id="youtube-url"
          name="url"
          type="text"
          inputMode="url"
          className="import-input"
          placeholder="YouTube の URL を貼る"
          value={url}
          onChange={(event) => setUrl(event.target.value)}
          maxLength={2048}
          autoComplete="off"
          required
          disabled={disabled}
        />
        <div className="import-card-submit">
          <button type="submit" className="button-primary" disabled={disabled || !url.trim()}>
            {busy ? "取り込み中…" : "字幕を取り込む"}
          </button>
        </div>
      </form>
    </section>
  );
}

function YoutubeMark() {
  return (
    <svg className="import-mark import-mark-youtube" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M21.6 7.2a2.5 2.5 0 0 0-1.8-1.8C18.2 5 12 5 12 5s-6.2 0-7.8.4A2.5 2.5 0 0 0 2.4 7.2 26 26 0 0 0 2 12a26 26 0 0 0 .4 4.8 2.5 2.5 0 0 0 1.8 1.8C5.8 19 12 19 12 19s6.2 0 7.8-.4a2.5 2.5 0 0 0 1.8-1.8A26 26 0 0 0 22 12a26 26 0 0 0-.4-4.8zM10 15V9l5.2 3z" />
    </svg>
  );
}
