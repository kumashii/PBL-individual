import { auth } from "@/lib/auth/server";

// ログインしていなければ、どの画面もログイン画面に移す（issue #37）。
// /api/auth と /auth/sign-in・/auth/sign-up は、Neon Auth が最初からログインなしで通す。
export default auth.middleware({ loginUrl: "/auth/sign-in" });

export const config = {
  // Next.js の静的ファイルと、アプリのアイコン（issue #62）は確かめない。
  // アイコンまでログイン画面へ回すと、ログイン画面のタブにアイコンが出ないため。
  matcher: ["/((?!_next/static|_next/image|favicon.ico|icon.svg|apple-icon.png).*)"],
};
