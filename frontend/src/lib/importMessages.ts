import { ApiError, SUBTITLE_FILE_EXTENSIONS, SUBTITLE_FILE_MAX_BYTES } from "@/lib/api";

export type ImportKind = "youtube" | "file";

const FILE_TOO_LARGE_MESSAGE = "ファイルが大きすぎます。2MB 以下のファイルを選んでください。";
const UNSUPPORTED_FORMAT_MESSAGE = "対応していない形式です。.srt または .vtt のファイルを選んでください。";
const FILE_HINT = "字幕ファイル（.srt / .vtt）を読み込むこともできます。";

/** 送る前に分かる問題（形式と大きさ）を確かめる。問題がなければ null。 */
export function checkSubtitleFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!SUBTITLE_FILE_EXTENSIONS.some((extension) => name.endsWith(extension))) {
    return UNSUPPORTED_FORMAT_MESSAGE;
  }
  if (file.size > SUBTITLE_FILE_MAX_BYTES) {
    return FILE_TOO_LARGE_MESSAGE;
  }
  return null;
}

/**
 * API のエラーを、画面に出す日本語にする。
 * バックエンドは原因ごとの日本語の message を返すので、基本はそれをそのまま使う。
 * 通信できないときと、サーバー内部のエラーだけは、次にどうすればよいかがわかる文に置き換える。
 */
export function describeImportError(error: unknown, kind: ImportKind): string {
  if (!(error instanceof ApiError)) {
    return fallbackMessage(kind);
  }
  if (error.code === "NETWORK_ERROR") {
    return "サーバーに接続できませんでした。アプリが起動しているか確認して、もう一度試してください。";
  }
  if (error.code === "INTERNAL_ERROR" || error.status >= 500) {
    return "サーバーで問題が起きました。しばらくしてから、もう一度試してください。";
  }
  if (error.code === "YOUTUBE_TRANSCRIPT_UNAVAILABLE") {
    const message = error.message || "この動画の英語字幕を取得できませんでした。";
    // 設計書 7.2: 字幕が取れないときは、ファイル読み込みへの案内を添えてよい。重複しないときだけ足す。
    return message.includes("字幕ファイル") ? message : `${message} ${FILE_HINT}`;
  }
  if (error.code === "FILE_TOO_LARGE" || error.status === 413) {
    return error.message || FILE_TOO_LARGE_MESSAGE;
  }
  if (error.code === "UNSUPPORTED_SUBTITLE_FORMAT") {
    return error.message || UNSUPPORTED_FORMAT_MESSAGE;
  }
  return error.message || fallbackMessage(kind);
}

function fallbackMessage(kind: ImportKind): string {
  return kind === "youtube"
    ? "字幕を取り込めませんでした。URL を確認して、もう一度試してください。"
    : "ファイルを取り込めませんでした。ファイルを確認して、もう一度試してください。";
}
