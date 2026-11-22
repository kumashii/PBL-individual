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
    <section className="card" aria-labelledby="youtube-import-title">
      <h2 id="youtube-import-title">YouTube から学ぶ</h2>
      <form className="import-form" onSubmit={onSubmit} aria-busy={busy}>
        <label htmlFor="youtube-url">YouTube の URL または動画 ID</label>
        <div className="import-row">
          <input
            id="youtube-url"
            name="url"
            type="text"
            inputMode="url"
            placeholder="https://www.youtube.com/watch?v=..."
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            maxLength={2048}
            autoComplete="off"
            required
            disabled={disabled}
          />
          <button type="submit" className="button-primary" disabled={disabled || !url.trim()}>
            {busy ? "取り込み中…" : "字幕を取り込む"}
          </button>
        </div>
        <p className="hint">英語の字幕がある動画だけ取り込めます。</p>
      </form>
    </section>
  );
}
