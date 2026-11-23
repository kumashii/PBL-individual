"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useState } from "react";

import { useVocabulary } from "@/components/VocabularyProvider";
import { SIGN_IN_PATH } from "@/lib/api";
import { authClient } from "@/lib/auth/client";

export function AppHeader() {
  const { items, loading, error } = useVocabulary();
  const pathname = usePathname();
  const session = authClient.useSession();
  const [signingOut, setSigningOut] = useState(false);
  const user = session.data?.user ?? null;

  async function signOut() {
    setSigningOut(true);
    try {
      await authClient.signOut();
    } finally {
      // 読み込み直して、前の人の単語帳などを画面に残さない。
      window.location.assign(SIGN_IN_PATH);
    }
  }

  // ログイン・登録の画面と、ログインしていない間は、メニューを出さない。
  if (user === null || pathname.startsWith("/auth/")) {
    return (
      <header className="header header-row">
        <h1>
          <Link href="/">英語字幕学習アプリ</Link>
        </h1>
      </header>
    );
  }

  return (
    <header className="header header-row">
      <h1>
        <Link href="/">英語字幕学習アプリ</Link>
      </h1>
      <nav className="header-nav" aria-label="メニュー">
        <Link href="/" className="header-link" aria-current={pathname === "/" ? "page" : undefined}>
          トップ
        </Link>
        <Link
          href="/vocabulary"
          className="header-link"
          aria-current={pathname === "/vocabulary" ? "page" : undefined}
        >
          単語帳
          {/* 読み込み中と、一覧を取れなかったときは 0 と見せない。保存してあるのに 0 と出ると、消えたと勘違いされるため。 */}
          {error ? (
            <span className="header-count header-count-error" title={error} aria-label={error}>
              !
            </span>
          ) : (
            <span className="header-count" aria-label={loading ? undefined : `保存済み ${items.length} 語`}>
              {loading ? "…" : items.length}
            </span>
          )}
        </Link>
        <Link href="/review" className="header-link" aria-current={pathname === "/review" ? "page" : undefined}>
          復習
        </Link>
        <span className="header-user">
          <span className="header-user-email" title={user.email}>
            {user.email}
          </span>
          <button type="button" className="button-secondary" onClick={signOut} disabled={signingOut}>
            {signingOut ? "ログアウト中…" : "ログアウト"}
          </button>
        </span>
      </nav>
    </header>
  );
}
