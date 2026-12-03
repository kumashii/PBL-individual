import { createNeonAuth } from "@neon/auth/next/server";
import { redirect } from "next/navigation";

/**
 * サーバー側の Neon Auth（issue #37）。パスワードはアプリで持たず、Neon Auth に任せる。
 * ログインの Cookie は、この画面（Next.js）の住所に置く。API（FastAPI）へは Cookie を送らず、JWT を Bearer で渡す。
 * NEON_AUTH_BASE_URL と NEON_AUTH_COOKIE_SECRET（32 文字以上）は環境変数で渡し、リポジトリには書かない。
 */
export const auth = createNeonAuth({
  baseUrl: requiredEnv("NEON_AUTH_BASE_URL"),
  cookies: {
    secret: requiredEnv("NEON_AUTH_COOKIE_SECRET"),
  },
});

/**
 * ログイン中なら、ログイン画面や登録画面を出さずにトップへ移す。
 * 戻るボタンで登録画面に戻り、同じメールアドレスでもう一度登録しようとして迷うのを防ぐ（オーナーの画面確認で発覚）。
 */
export async function redirectIfSignedIn(): Promise<void> {
  const { data } = await auth.getSession();
  if (data?.user) {
    redirect("/");
  }
}

function requiredEnv(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) {
    // 未設定のまま動かすと、どの画面も原因のわかりにくいエラーになる。何を設定すればよいかを出す。
    throw new Error(`${name} が設定されていません。.env に書いてください（README の「ログイン」）。`);
  }
  return value;
}
