"use client";

import { FormEvent, useRef, useState } from "react";

import { SUBTITLE_FILE_EXTENSIONS } from "@/lib/api";

type Props = {
  disabled: boolean;
  busy: boolean;
  /** 取り込みに成功したら true を返す。成功したときだけ選んだファイルを外す。 */
  onImport: (file: File) => Promise<boolean>;
};

export function SubtitleFileImportForm({ disabled, busy, onImport }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (file === null) {
      return;
    }
    if (await onImport(file)) {
      // input type="file" は値を state で持てないため、フォームごとリセットして選択を外す。
      formRef.current?.reset();
      setFile(null);
    }
  }

  return (
    <section className="card" aria-labelledby="file-import-title">
      <h2 id="file-import-title">または、字幕ファイルを読み込む</h2>
      <form ref={formRef} className="import-form" onSubmit={onSubmit} aria-busy={busy}>
        <label htmlFor="subtitle-file">字幕ファイル（.srt / .vtt、UTF-8、2MB まで）</label>
        <div className="import-row">
          <input
            id="subtitle-file"
            name="file"
            type="file"
            accept={SUBTITLE_FILE_EXTENSIONS.join(",")}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            required
            disabled={disabled}
          />
          <button type="submit" className="button-primary" disabled={disabled || file === null}>
            {busy ? "取り込み中…" : "ファイルを取り込む"}
          </button>
        </div>
        <p className="hint">ドラマや映画の字幕は、手元のファイルから取り込めます。</p>
      </form>
    </section>
  );
}
