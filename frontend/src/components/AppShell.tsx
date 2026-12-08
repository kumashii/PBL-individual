"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { AppMark } from "@/components/AppMark";
import { useProfile } from "@/components/ProfileProvider";
import { useVocabulary } from "@/components/VocabularyProvider";
import { SIGN_IN_PATH } from "@/lib/api";
import { authClient } from "@/lib/auth/client";
import { initialOf } from "@/lib/profile";

// 開いた・畳んだの状態をブラウザに覚えさせる。学習画面とほかの画面で分けて覚える。
// 学習画面は動画と字幕を広く見せたいので畳んで使い、ほかの画面は説明付きのメニューを開いて使う、という使い分けを
// 1 つの状態で覚えると、画面を移るたびに開いたり畳んだりし直すことになるため（issue #48）。
const STORAGE_KEYS = { study: "sidebar-collapsed:study", other: "sidebar-collapsed:other" } as const;
type Area = keyof typeof STORAGE_KEYS;
// 何も覚えていないときの状態。学習画面だけ畳む。
const DEFAULT_COLLAPSED: Record<Area, boolean> = { study: true, other: false };

type NavItem = { href: string; label: string; note: string; icon: ReactNode };

/**
 * 全画面の骨組み。ログインしていれば左にメニューを置き、右に各画面の中身を出す（issue #48）。
 * ログイン・登録の画面と、ログインしていない間は、アプリ名だけのヘッダーにする。
 * 単語帳の件数をどの画面からも見られるように、メニューに件数を出す。
 * 一番下には表示名とメールアドレスを出し、押すとプロフィールを開く（issue #76）。
 */
export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const session = authClient.useSession();
  const user = session.data?.user ?? null;

  const withSidebar = user !== null && !pathname.startsWith("/auth/");

  // 中身（children）は、メニューの有り無しにかかわらず、同じ入れ物の同じ位置に置く（issue #72）。
  // 置き場所が変わると React は中身を作り直し、ログインの確認が終わった瞬間に、取り込みの結果の帯や
  // 入力途中の値が消えていた。入れ替えるのは、上のヘッダーと左のメニューだけにする。
  // メニューが無いときの入れ物は display: contents にして、今までどおりの並び（ヘッダーの下に中身）に見せる。
  return (
    <div className={withSidebar ? "app-shell" : "app-plain"}>
      {withSidebar ? (
        <Sidebar pathname={pathname} email={user.email} />
      ) : (
        <header className="header">
          <h1>
            <Link href="/" className="header-brand">
              <AppMark size={28} />
              英語字幕学習アプリ
            </Link>
          </h1>
        </header>
      )}
      <div className={withSidebar ? "app-content" : "app-plain"}>{children}</div>
    </div>
  );
}

function Sidebar({ pathname, email }: { pathname: string; email: string }) {
  const { items, loading, error } = useVocabulary();
  const { displayName, loading: profileLoading } = useProfile();
  const [signingOut, setSigningOut] = useState(false);
  const area: Area = pathname.startsWith("/study/") ? "study" : "other";
  const [stored, setStored] = useState<Partial<Record<Area, boolean>>>({});

  // 覚えた状態は、画面を出したあとに読む。サーバーで作る最初の画面には localStorage が無く、
  // 最初から読むと、サーバーとブラウザで画面が食い違う（ハイドレーションのずれ）ため。
  useEffect(() => {
    const next: Partial<Record<Area, boolean>> = {};
    for (const key of Object.keys(STORAGE_KEYS) as Area[]) {
      try {
        const value = window.localStorage.getItem(STORAGE_KEYS[key]);
        if (value === "1" || value === "0") {
          next[key] = value === "1";
        }
      } catch {
        // プライベートウィンドウなどで読めないときは、既定の状態で動かす。
      }
    }
    setStored(next);
  }, []);

  const collapsed = stored[area] ?? DEFAULT_COLLAPSED[area];

  function setCollapsed(value: boolean) {
    setStored((current) => ({ ...current, [area]: value }));
    try {
      window.localStorage.setItem(STORAGE_KEYS[area], value ? "1" : "0");
    } catch {
      // 覚えられなくても、今の画面での開け閉めはできる。
    }
  }

  async function signOut() {
    setSigningOut(true);
    try {
      await authClient.signOut();
    } finally {
      // 読み込み直して、前の人の単語帳などを画面に残さない。
      window.location.assign(SIGN_IN_PATH);
    }
  }

  const navItems: NavItem[] = [
    { href: "/", label: "トップ", note: "字幕を取り込む", icon: <HomeIcon /> },
    { href: "/vocabulary", label: "単語帳", note: "保存した単語", icon: <BookIcon /> },
    { href: "/review", label: "復習", note: "カードで覚える", icon: <CardsIcon /> },
  ];

  return (
    <aside className={`sidebar${collapsed ? " is-collapsed" : ""}`}>
      <div className="sidebar-brand">
        <Link href="/" className="sidebar-title">
          <AppMark size={28} />
          <span>英語字幕学習アプリ</span>
        </Link>
        {/* 畳んだときはアプリのマーク（クマ。issue #62）にし、マウスを乗せる（キーボードで移る）と「開く」アイコンに変える。
            マークと開くボタンを縦に並べるとごちゃつくので、1 つのボタンにまとめた（オーナーの判断、issue #48）。 */}
        <button
          type="button"
          className="sidebar-mark"
          onClick={() => setCollapsed(false)}
          aria-label="メニューを開く"
          aria-expanded={false}
          title="メニューを開く"
        >
          <span className="sidebar-mark-logo" aria-hidden="true">
            <AppMark size={36} />
          </span>
          <span className="sidebar-mark-open" aria-hidden="true">
            <PanelIcon open />
          </span>
        </button>
        <button
          type="button"
          className="sidebar-toggle"
          onClick={() => setCollapsed(true)}
          aria-label="メニューを畳む"
          aria-expanded={true}
          title="メニューを畳む"
        >
          <PanelIcon open={false} />
        </button>
      </div>

      <nav className="sidebar-nav" aria-label="メニュー">
        {navItems.map((item) => {
          const current = pathname === item.href;
          const isVocabulary = item.href === "/vocabulary";
          return (
            <Link
              key={item.href}
              href={item.href}
              className="sidebar-link"
              aria-current={current ? "page" : undefined}
              title={collapsed ? item.label : undefined}
            >
              <span className="sidebar-icon" aria-hidden="true">
                {item.icon}
              </span>
              <span className="sidebar-text">
                <span className="sidebar-label">{item.label}</span>
                <span className="sidebar-note">{item.note}</span>
              </span>
              {/* 読み込み中と、一覧を取れなかったときは 0 と見せない。保存してあるのに 0 と出ると、消えたと勘違いされるため。 */}
              {isVocabulary ? (
                error ? (
                  <span className="sidebar-count sidebar-count-error" title={error} aria-label={error}>
                    !
                  </span>
                ) : (
                  <span className="sidebar-count" aria-label={loading ? undefined : `保存済み ${items.length} 語`}>
                    {loading ? "…" : items.length}
                  </span>
                )
              ) : null}
            </Link>
          );
        })}
      </nav>

      <div className="sidebar-user">
        {/* 名前とメールアドレスの所を押すと、プロフィールを開く（issue #76）。
            プロフィールは学習の画面ではないので、上のメニューの項目には並べない（オーナーの判断）。 */}
        <Link
          href="/profile"
          className="sidebar-me"
          aria-current={pathname === "/profile" ? "page" : undefined}
          aria-label={`プロフィール（${displayName ?? email}）`}
          title={collapsed ? "プロフィール" : undefined}
        >
          <span className={`sidebar-avatar${displayName ? "" : " is-empty"}`} aria-hidden="true">
            {displayName ? initialOf(displayName) : <PersonIcon />}
          </span>
          <span className="sidebar-me-text">
            {displayName ? (
              <span className="sidebar-me-name">{displayName}</span>
            ) : (
              <span className="sidebar-me-hint">{profileLoading ? "" : "名前を決める"}</span>
            )}
            <span className="sidebar-email" title={email}>
              {email}
            </span>
          </span>
          <span className="sidebar-me-arrow" aria-hidden="true">
            <ChevronIcon />
          </span>
        </Link>
        <button
          type="button"
          className="button-secondary sidebar-signout"
          onClick={signOut}
          disabled={signingOut}
          aria-label="ログアウト"
          title={collapsed ? "ログアウト" : undefined}
        >
          <span className="sidebar-signout-icon" aria-hidden="true">
            <SignOutIcon />
          </span>
          <span className="sidebar-signout-text">{signingOut ? "ログアウト中…" : "ログアウト"}</span>
        </button>
      </div>
    </aside>
  );
}

function Svg({ children, size = 24 }: { children: ReactNode; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {children}
    </svg>
  );
}

function HomeIcon() {
  return (
    <Svg>
      <path d="M3 10.5 12 3l9 7.5" />
      <path d="M5 9.5V21h14V9.5" />
    </Svg>
  );
}

function BookIcon() {
  return (
    <Svg>
      <path d="M4 4h11a3 3 0 0 1 3 3v13H7a3 3 0 0 1-3-3z" />
      <path d="M4 17a3 3 0 0 1 3-3h11" />
    </Svg>
  );
}

function CardsIcon() {
  return (
    <Svg>
      <rect x="3" y="6" width="14" height="14" rx="2" />
      <path d="M7 3h12a2 2 0 0 1 2 2v12" />
    </Svg>
  );
}

function SignOutIcon() {
  return (
    <Svg size={20}>
      <path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" />
      <path d="M10 16l-4-4 4-4" />
      <path d="M6 12h10" />
    </Svg>
  );
}

function PersonIcon() {
  return (
    <Svg size={20}>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21a8 8 0 0 1 16 0" />
    </Svg>
  );
}

function ChevronIcon() {
  return (
    <Svg size={18}>
      <path d="M9 6l6 6-6 6" />
    </Svg>
  );
}

/** メニューの開け閉めのアイコン。open なら「開く」（右向き）、そうでなければ「畳む」（左向き）。 */
function PanelIcon({ open }: { open: boolean }) {
  return (
    <Svg size={20}>
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <path d="M9 4v16" />
      <path d={open ? "M13 10l2 2-2 2" : "M16 10l-2 2 2 2"} />
    </Svg>
  );
}
