import { auth } from "@/lib/auth/server";

// ブラウザからのログイン・登録・ログアウトを受け、Neon Auth へ中継する。
export const { GET, POST, PUT, PATCH, DELETE } = auth.handler();
