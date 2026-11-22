"use client";

import { createAuthClient } from "@neon/auth/next";

/** ブラウザ側の Neon Auth。/api/auth/* を通してログインする。 */
export const authClient = createAuthClient();

/**
 * API に渡す通行証（JWT）を返す。ログインしていなければ null。
 * 通行証の期限は 15 分。SDK は期限が近いと取り直すので、使うたびにここから取る（自分では持たない）。
 * refresh を true にすると、Cookie に残った古いセッション情報を使わずに取り直す（401 のあとの再送用）。
 */
export async function getAccessToken(refresh = false): Promise<string | null> {
  const { data } = await authClient.getSession(refresh ? { query: { disableCookieCache: true } } : undefined);
  return data?.session?.token ?? null;
}
