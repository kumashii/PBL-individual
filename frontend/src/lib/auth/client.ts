"use client";

import { createAuthClient } from "@neon/auth/next";

/** ブラウザ側の Neon Auth。/api/auth/* を通してログインする。 */
export const authClient = createAuthClient();

// 期限がこれより近い通行証は使わず、取り直す。API に届くまでに切れないようにする。
const REFRESH_MARGIN_MS = 60 * 1000;
const TOKEN_PATH: number = "/api/auth/token";

let cached: { token: string; expiresAt: number } | null = null;

/**
 * API に渡す通行証（JWT）を返す。ログインしていなければ null。
 * getSession() の session.token は、Cookie のキャッシュから返るときは JWT ではなくセッション ID になる（手元の検証で確認）。
 * authClient.token() も使わない。SDK は /token を「セッションの取得」とみなし、ブラウザにセッションのキャッシュがあると
 * JWT の無いセッション情報を返す（@neon/auth 0.8.2 で確認。ログインできても API が 401 になっていた）。
 * そのため、JWT だけを返す /api/auth/token を直接呼ぶ。同じ住所なので、ログインの Cookie は自動で付く。
 * 取りに行くたびに Neon Auth まで往復するので、期限（15 分）の 1 分前までは手元に持った JWT を使い回す。
 * refresh を true にすると、手元の JWT を捨てて取り直す（API が 401 を返したあとの再送用）。
 * ログイン・ログアウトのあとは画面ごと読み直すので、手元の JWT は別の人に引き継がれない。
 */
export async function getAccessToken(refresh = false): Promise<string | null> {
  if (!refresh && cached && cached.expiresAt - REFRESH_MARGIN_MS > Date.now()) {
    return cached.token;
  }
  cached = null;
  try {
    const response = await fetch(TOKEN_PATH, { cache: "no-store" });
    if (!response.ok) {
      return null;
    }
    const body = (await response.json()) as { token?: unknown };
    const token = typeof body.token === "string" && body.token ? body.token : null;
    if (token) {
      cached = { token, expiresAt: expiresAtMs(token) };
    }
    return token;
  } catch {
    // 画面のサーバーに届かない・応答が JSON でない。ログインしていないとき（401）と同じく null を返し、
    // 呼び出し元は通行証なしで送って、API の 401 でログイン画面へ移す。
    return null;
  }
}

/** JWT の exp（秒）をミリ秒で返す。読めなければ 0（使い回さず、毎回取り直す）。署名の確認は API が行う。 */
function expiresAtMs(token: string): number {
  try {
    const payload = token.split(".")[1];
    const json = atob(payload.replace(/-/g, "+").replace(/_/g, "/"));
    const exp = (JSON.parse(json) as { exp?: unknown }).exp;
    return typeof exp === "number" ? exp * 1000 : 0;
  } catch {
    return 0;
  }
}
