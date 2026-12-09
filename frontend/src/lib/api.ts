import { getAccessToken } from "@/lib/auth/client";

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
  /** 英英辞書の語釈。日本語の意味が無い語のときだけ画面に出す。 */
  meanings: DictionaryMeaning[];
  /** 英和辞書（EJDict）の日本語の意味。区切りごとに 1 件。 */
  japanese_meanings: string[];
  /** 変化形を元の形で引いたときの元の形（failed → fail）。そのままの形で引けたら null（issue #43）。 */
  base_form: string | null;
  /** そのときの変化の名前（「過去形・過去分詞」など）。 */
  inflection: string | null;
};

export type VocabularyItem = {
  id: string;
  word: string;
  definition: string | null;
  pronunciation: string | null;
  source_sentence: string | null;
  source_id: string | null;
  cue_id: string | null;
  created_at: string;
  /** 復習カードの結果（issue #45）。unknown: まだ答えていない / learning: まだ / known: 覚えた。 */
  review_status: ReviewStatus;
  last_reviewed_at: string | null;
};

export type ReviewStatus = "unknown" | "learning" | "known";

/** 復習カードで押した答え。「覚えた」か「まだ」。 */
export type ReviewResult = Exclude<ReviewStatus, "unknown">;

export type VocabularyItemCreate = {
  word: string;
  definition: string | null;
  pronunciation: string | null;
  source_sentence: string | null;
  source_id: string | null;
  cue_id: string | null;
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
  return (await send<T>(path, init)).body;
}

export const SIGN_IN_PATH = "/auth/sign-in";

// 応答のステータスも返す。保存の API は、新しく保存したか（201）、もうあったか（200）をステータスで伝えるため。
// API はログインが要る（issue #37）。通行証（JWT）を Authorization: Bearer で付ける。
// 401 なら、通行証の期限切れかもしれないので取り直して 1 回だけ送り直す。それでも 401 ならログイン画面へ移す。
async function send<T>(path: string, init?: RequestInit): Promise<{ status: number; body: T }> {
  let response = await fetchWithToken(path, init, false);
  if (response.status === 401) {
    response = await fetchWithToken(path, init, true);
    if (response.status === 401) {
      redirectToSignIn();
    }
  }
  if (!response.ok) {
    throw await toApiError(response);
  }
  return { status: response.status, body: (await response.json()) as T };
}

async function fetchWithToken(path: string, init: RequestInit | undefined, refreshToken: boolean): Promise<Response> {
  let token: string | null;
  try {
    token = await getAccessToken(refreshToken);
  } catch {
    // 通行証を取れない（画面のサーバーに届かない）ときは、通行証なしで送り、API の 401 に任せる。
    token = null;
  }
  const headers = new Headers(init?.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  try {
    return await fetch(`${apiBase()}${path}`, { cache: "no-store", ...init, headers });
  } catch {
    // fetch はサーバーに届かないとき（停止中、CORS など）に例外を投げる。HTTP のエラーとは分けて伝える。
    throw new ApiError("NETWORK_ERROR", "サーバーに接続できませんでした。", 0);
  }
}

function redirectToSignIn(): void {
  if (typeof window !== "undefined" && window.location.pathname !== SIGN_IN_PATH) {
    window.location.assign(SIGN_IN_PATH);
  }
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

export async function listVocabulary(): Promise<VocabularyItem[]> {
  const body = await request<{ items: VocabularyItem[] }>("/api/vocabulary");
  return body.items;
}

/** 単語帳に保存する。created が false なら、同じ字幕行の同じ単語がもう保存してあった。 */
export async function saveVocabularyItem(
  input: VocabularyItemCreate,
): Promise<{ item: VocabularyItem; created: boolean }> {
  const { status, body } = await send<VocabularyItem>("/api/vocabulary", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return { item: body, created: status === 201 };
}

/** 復習カードの答えを記録する（issue #45）。最後の答えで上書きされる。 */
export function reviewVocabularyItem(itemId: string, result: ReviewResult): Promise<VocabularyItem> {
  return request<VocabularyItem>(`/api/vocabulary/${encodeURIComponent(itemId)}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ result }),
  });
}

export async function deleteVocabularyItem(itemId: string): Promise<void> {
  await request<{ status: string; id: string }>(`/api/vocabulary/${encodeURIComponent(itemId)}`, {
    method: "DELETE",
  });
}

// 字幕のカタカナの読み（issue #49）

export type KatakanaChunk = {
  /** 字幕の本文の中の位置（start は含む、end は含まない）。 */
  start: number;
  end: number;
  kana: string;
};

export type KatakanaLine = {
  cue_id: string;
  /** ok: 読みがある / failed: AI の答えが字幕と合わず、読みを作れなかった。 */
  status: "ok" | "failed";
  chunks: KatakanaChunk[];
};

export type AiUsage = {
  date: string;
  used: number;
  limit: number;
  remaining: number;
};

/** 保存してある読みを返す。AI は呼ばない。 */
export async function listKatakana(sourceId: string): Promise<KatakanaLine[]> {
  const body = await request<{ items: KatakanaLine[] }>(`/api/sources/${encodeURIComponent(sourceId)}/katakana`);
  return body.items;
}

/** 指定した行（20 行まで）の読みを返す。まだ無い行は、バックエンドが 1 回で AI に頼んで作る。 */
export async function generateKatakana(sourceId: string, cueIds: string[]): Promise<KatakanaLine[]> {
  const body = await request<{ items: KatakanaLine[] }>(`/api/sources/${encodeURIComponent(sourceId)}/katakana`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cue_ids: cueIds }),
  });
  return body.items;
}

export function getAiUsage(): Promise<AiUsage> {
  return request<AiUsage>("/api/ai/usage");
}

// 字幕の一文ごとの日本語訳（issue #52）。1 日の回数はカタカナと共通（getAiUsage）。

export type TranslationLine = {
  cue_id: string;
  /** ok: 訳がある / failed: AI の答えにこの行の訳が無く、作れなかった。 */
  status: "ok" | "failed";
  text: string;
};

/** 保存してある訳を返す。AI は呼ばない。 */
export async function listTranslations(sourceId: string): Promise<TranslationLine[]> {
  const body = await request<{ items: TranslationLine[] }>(`/api/sources/${encodeURIComponent(sourceId)}/translations`);
  return body.items;
}

/** 指定した行（20 行まで）の訳を返す。まだ無い行は、バックエンドが 1 回で AI に頼んで作る。 */
export async function generateTranslations(sourceId: string, cueIds: string[]): Promise<TranslationLine[]> {
  const body = await request<{ items: TranslationLine[] }>(`/api/sources/${encodeURIComponent(sourceId)}/translations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cue_ids: cueIds }),
  });
  return body.items;
}

// プロフィール（issue #76）

export type ProfileWeek = {
  /** その週の月曜日（日本時間、YYYY-MM-DD）。 */
  week_start: string;
  /** その週に新しく保存した単語の数。 */
  saved: number;
  /** その週の終わりに単語帳にあった単語の数。 */
  total: number;
};

export type ProfileStats = {
  vocabulary_count: number;
  /** 復習で一度でも答えた単語の数（覚えた + まだ）。 */
  reviewed_count: number;
  known_count: number;
  learning_count: number;
  unreviewed_count: number;
  /** 今週を含む最近 8 週。古い週から並ぶ。 */
  weeks: ProfileWeek[];
};

/** プロフィールのアイコン（issue #80）。animal が null なら、まだ選んでいない（頭文字の丸）。 */
export type Avatar = {
  animal: string | null;
  /** 今つけて見せる小物。条件を下回った小物は null になる。 */
  accessory: string | null;
};

export type Accessory = {
  key: string;
  unlocked: boolean;
  /** 使えるようになる条件。vocabulary は単語帳の単語数、known は覚えた数。最初から使えるものは null。 */
  requirement_kind: "vocabulary" | "known" | null;
  requirement_count: number;
};

export type Profile = {
  email: string | null;
  display_name: string | null;
  avatar: Avatar;
  accessories: Accessory[];
  stats: ProfileStats;
};

/**
 * API の答えを、画面が使う形にそろえる。
 * 画面（Vercel）は API（Render）より先に新しくなるので、デプロイの間は、まだ `avatar` や `accessories` を返さない
 * 古い API と話すことがある。そのときも画面全体が止まらないよう、無い値は「未設定」として埋める（issue #80）。
 */
function normalizeProfile(raw: Partial<Profile> & Pick<Profile, "email" | "display_name" | "stats">): Profile {
  return {
    ...raw,
    avatar: { animal: raw.avatar?.animal ?? null, accessory: raw.avatar?.accessory ?? null },
    accessories: raw.accessories ?? [],
  };
}

export async function getProfile(): Promise<Profile> {
  return normalizeProfile(await request<Profile>("/api/profile"));
}

/** 表示名を保存する。空・長すぎる名前は INVALID_REQUEST（400）で、message に理由が入る。 */
export async function updateDisplayName(displayName: string): Promise<Profile> {
  return normalizeProfile(
    await request<Profile>("/api/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ display_name: displayName }),
    }),
  );
}

/** アイコンの動物と小物を保存する。用意していない名前・まだ使えない小物は INVALID_REQUEST（400）。 */
export async function updateAvatar(avatar: Avatar): Promise<Profile> {
  return normalizeProfile(
    await request<Profile>("/api/profile/avatar", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(avatar),
    }),
  );
}
