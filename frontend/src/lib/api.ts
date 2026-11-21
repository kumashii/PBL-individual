export type Source = {
  id: string;
  source_type: string;
  title: string | null;
  youtube_video_id: string | null;
  original_filename: string | null;
  language: string;
  created_at: string;
};

type ErrorBody = {
  error?: {
    message?: string;
  };
};

function apiBase(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  return configured.replace(/\/$/, "");
}

async function errorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const body = (await response.json()) as ErrorBody;
    return body.error?.message || fallback;
  } catch {
    return fallback;
  }
}

export async function listSources(): Promise<Source[]> {
  const response = await fetch(`${apiBase()}/api/sources`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await errorMessage(response, "一覧を取得できませんでした。"));
  }
  const body = (await response.json()) as { items: Source[] };
  return body.items;
}

export async function createSource(title: string): Promise<Source> {
  const response = await fetch(`${apiBase()}/api/sources`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await errorMessage(response, "保存できませんでした。"));
  }
  return (await response.json()) as Source;
}
