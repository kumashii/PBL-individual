export type Source = {
  id: string;
  source_type: "youtube" | "file";
  title: string | null;
  youtube_video_id: string | null;
  original_filename: string | null;
  language: string;
  created_at: string;
};

export type SourceImportResult = Source & {
  cue_count: number;
};

export type SubtitleCue = {
  id: string;
  cue_index: number;
  start_ms: number;
  end_ms: number;
  text: string;
};

export type SourceDetail = Source & {
  cues: SubtitleCue[];
};

export type DictionaryMeaning = {
  part_of_speech: string | null;
  definitions: string[];
};

export type DictionaryEntry = {
  word: string;
  pronunciation: string | null;
  meanings: DictionaryMeaning[];
};

// バックエンドと同じ上限（docs/design.md 3.3）。送る前に確かめ、大きなファイルを無駄に送らない。
export const SUBTITLE_FILE_MAX_BYTES = 2 * 1024 * 1024;
export const SUBTITLE_FILE_EXTENSIONS = [".srt", ".vtt"];

type ErrorBody = {
  error?: {
    code?: string;
    message?: string;
  };
};

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

function apiBase(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  return configured.replace(/\/$/, "");
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${apiBase()}${path}`, { cache: "no-store", ...init });
  } catch {
    // fetch はサーバーに届かないとき（停止中、CORS など）に例外を投げる。HTTP のエラーとは分けて伝える。
    throw new ApiError("NETWORK_ERROR", "サーバーに接続できませんでした。", 0);
  }
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as T;
}

async function toApiError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as ErrorBody;
    return new ApiError(
      body.error?.code ?? "UNKNOWN_ERROR",
      body.error?.message ?? "",
      response.status,
    );
  } catch {
    // 設計書 7 章の形でない応答（プロキシのエラーページなど）でも、ステータスから案内できるようにする。
    return new ApiError("UNKNOWN_ERROR", "", response.status);
  }
}

export async function listSources(): Promise<Source[]> {
  const body = await request<{ items: Source[] }>("/api/sources");
  return body.items;
}

export function getSource(sourceId: string): Promise<SourceDetail> {
  return request<SourceDetail>(`/api/sources/${encodeURIComponent(sourceId)}`);
}

export function lookupWord(word: string): Promise<DictionaryEntry> {
  return request<DictionaryEntry>(`/api/dictionary?word=${encodeURIComponent(word)}`);
}

export function importYoutubeSource(url: string): Promise<SourceImportResult> {
  return request<SourceImportResult>("/api/sources/youtube", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
}

export function importSubtitleFile(file: File): Promise<SourceImportResult> {
  const form = new FormData();
  form.append("file", file);
  // Content-Type は付けない。ブラウザが multipart の境界（boundary）付きで付ける。
  return request<SourceImportResult>("/api/sources/files", { method: "POST", body: form });
}
