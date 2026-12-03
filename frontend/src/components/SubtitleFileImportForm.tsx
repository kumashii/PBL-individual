"use client";

import { type DragEvent, FormEvent, useRef, useState } from "react";

import { SUBTITLE_FILE_EXTENSIONS } from "@/lib/api";
import { checkSubtitleFile } from "@/lib/importMessages";

type Props = {
  disabled: boolean;
  busy: boolean;
  /** 取り込みに成功したら true を返す。成功したときだけ選んだファイルを外す。 */
  onImport: (file: File) => Promise<boolean>;
};

/**
 * 字幕ファイルを選んで取り込む（issue #61）。
 * ブラウザ標準のファイル選択は見えなくし、点線の枠にする。枠へのドロップでも、「ファイルを選ぶ」ボタンでも選べる。
 * 形式と大きさは、選んだその場で確かめて枠の中に出し、正しいファイルのときだけ「ファイルを取り込む」を押せるようにする。
 */
export function SubtitleFileImportForm({ disabled, busy, onImport }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function choose(next: File | null) {
    setFile(next);
    setProblem(next === null ? null : checkSubtitleFile(next));
  }

  function openPicker() {
    if (!disabled) {
      inputRef.current?.click();
    }
  }

  function onDragOver(event: DragEvent<HTMLDivElement>) {
    // preventDefault しないと、ブラウザがファイルを開いてしまい、drop も届かない。
    event.preventDefault();
    if (!disabled) {
      setDragging(true);
    }
  }

  function onDragLeave(event: DragEvent<HTMLDivElement>) {
    // 枠の中の部品の上に移っただけのときは、ドラッグ中のままにする（青い枠がちらつかないように）。
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setDragging(false);
    }
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (disabled) {
      return;
    }
    const dropped = event.dataTransfer.files[0];
    if (dropped !== undefined) {
      choose(dropped);
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (file === null || problem !== null) {
      return;
    }
    if (await onImport(file)) {
      choose(null);
      // 同じファイルを続けて選んでも change が届くよう、input の値も空にする。
      if (inputRef.current !== null) {
        inputRef.current.value = "";
      }
    }
  }

  const zoneClass = ["file-drop", dragging ? "is-dragging" : "", file !== null ? (problem ? "is-error" : "is-selected") : ""]
    .filter(Boolean)
    .join(" ");

  return (
    <section className="card import-card" aria-labelledby="file-import-title">
      <div className="import-card-head">
        <FileMark />
        <h2 id="file-import-title">字幕ファイルから</h2>
      </div>
      <form className="import-card-form" onSubmit={onSubmit} aria-busy={busy}>
        <input
          ref={inputRef}
          id="subtitle-file"
          name="file"
          type="file"
          className="visually-hidden"
          accept={SUBTITLE_FILE_EXTENSIONS.join(",")}
          onChange={(event) => choose(event.target.files?.[0] ?? null)}
          disabled={disabled}
          // 見えない input には Tab で移らない。キーボードでは「ファイルを選ぶ」「選び直す」のボタンから開く。
          tabIndex={-1}
          aria-hidden="true"
        />
        <div
          className={zoneClass}
          data-testid="file-drop"
          onDragOver={onDragOver}
          onDragEnter={onDragOver}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
          // 枠のどこを押しても選べるようにする。中のボタンを押したときは、ボタンの処理だけにする。
          onClick={(event) => {
            if (file === null && event.target === event.currentTarget) {
              openPicker();
            }
          }}
        >
          {file === null ? (
            <>
              <span className="file-drop-main">{dragging ? "ここで離すと選べます" : "ここにファイルをドロップ"}</span>
              <button type="button" className="button-secondary" onClick={openPicker} disabled={disabled}>
                ファイルを選ぶ
              </button>
              <span className="file-drop-sub">.srt / .vtt、UTF-8、2MB まで</span>
            </>
          ) : (
            <>
              <span className="file-drop-name">{file.name}</span>
              <span className="file-drop-sub">{formatFileSize(file.size)}</span>
              {problem ? (
                <span className="file-drop-error" role="alert">
                  {problem}
                </span>
              ) : null}
              <button type="button" className="button-secondary" onClick={openPicker} disabled={disabled}>
                選び直す
              </button>
            </>
          )}
        </div>
        <div className="import-card-submit">
          <button type="submit" className="button-primary" disabled={disabled || file === null || problem !== null}>
            {busy ? "取り込み中…" : "ファイルを取り込む"}
          </button>
        </div>
      </form>
    </section>
  );
}

/** ファイルの大きさを「47 KB」「2.6 MB」の形にする。1 KB 未満も 1 KB と出す（0 KB だと空に見えるため）。 */
export function formatFileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  }
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function FileMark() {
  return (
    <svg
      className="import-mark import-mark-file"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" />
      <path d="M14 3v5h5" />
      <path d="M9 13h6M9 17h4" />
    </svg>
  );
}
