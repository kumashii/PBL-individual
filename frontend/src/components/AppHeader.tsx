"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useVocabulary } from "@/components/VocabularyProvider";

export function AppHeader() {
  const { items, loading, error } = useVocabulary();
  const pathname = usePathname();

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
      </nav>
    </header>
  );
}
