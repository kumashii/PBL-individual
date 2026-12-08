import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/AppShell";

// ログインの状態と今の画面は、テストごとに差し替える（Neon Auth には問い合わせない）。
const auth = vi.hoisted(() => ({
  user: null as { email: string } | null,
  pathname: "/",
  displayName: null as string | null,
}));

vi.mock("next/navigation", () => ({
  usePathname: () => auth.pathname,
}));

vi.mock("@/lib/auth/client", () => ({
  authClient: {
    useSession: () => ({ data: auth.user ? { user: auth.user } : null }),
    signOut: async () => undefined,
  },
}));

vi.mock("@/components/VocabularyProvider", () => ({
  useVocabulary: () => ({ items: [], loading: false, error: null, refresh: async () => undefined }),
}));

vi.mock("@/components/ProfileProvider", () => ({
  useProfile: () => ({
    displayName: auth.displayName,
    avatar: { animal: null, accessory: null },
    loading: false,
    setDisplayName: () => undefined,
    setAvatar: () => undefined,
  }),
}));

afterEach(() => {
  cleanup();
  auth.user = null;
  auth.pathname = "/";
  auth.displayName = null;
});

/** 押すたびに数が増える中身。作り直されると 0 に戻るので、状態が残ったかを確かめられる。 */
function Counter() {
  const [count, setCount] = useState(0);
  return (
    <button type="button" onClick={() => setCount((value) => value + 1)}>
      押した回数 {count}
    </button>
  );
}

function renderShell() {
  return render(
    <AppShell>
      <Counter />
    </AppShell>,
  );
}

describe("全画面の骨組み（issue #72）", () => {
  it("ログインの確認が後から終わっても、中身を作り直さない", () => {
    const { rerender } = renderShell();
    fireEvent.click(screen.getByRole("button", { name: "押した回数 0" }));
    expect(screen.queryByRole("button", { name: "ログアウト" })).toBeNull();

    // ログインの確認が終わり、メニュー付きの形に変わる。
    auth.user = { email: "user@example.com" };
    rerender(
      <AppShell>
        <Counter />
      </AppShell>,
    );

    expect(screen.getByRole("button", { name: "ログアウト" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "押した回数 1" })).toBeTruthy();
  });

  it("ログアウトしてメニューが消えても、中身を作り直さない", () => {
    auth.user = { email: "user@example.com" };
    const { rerender } = renderShell();
    fireEvent.click(screen.getByRole("button", { name: "押した回数 0" }));

    auth.user = null;
    rerender(
      <AppShell>
        <Counter />
      </AppShell>,
    );

    expect(screen.queryByRole("button", { name: "ログアウト" })).toBeNull();
    expect(screen.getByRole("button", { name: "押した回数 1" })).toBeTruthy();
  });

  it("メニューが無いときは、ヘッダーと中身を、箱を作らない入れ物に入れる", () => {
    const { container } = renderShell();

    const wrapper = container.firstElementChild;
    expect(wrapper?.className).toBe("app-plain");
    expect(wrapper?.querySelector(":scope > header.header")).not.toBeNull();
    expect(wrapper?.querySelector(":scope > .app-plain > button")).not.toBeNull();
  });

  it("ログインしていても、ログイン画面ではメニューを出さない", () => {
    auth.user = { email: "user@example.com" };
    auth.pathname = "/auth/sign-in";
    const { container } = renderShell();

    expect(container.firstElementChild?.className).toBe("app-plain");
    expect(screen.queryByRole("button", { name: "ログアウト" })).toBeNull();
  });
});

describe("メニュー下のプロフィールへの入口（issue #76）", () => {
  it("表示名と頭文字を出し、押すとプロフィールを開く", () => {
    auth.user = { email: "user@example.com" };
    auth.displayName = "taro";
    renderShell();

    const link = screen.getByRole("link", { name: "プロフィール（taro）" });
    expect(link.getAttribute("href")).toBe("/profile");
    expect(link.getAttribute("aria-current")).toBeNull();
    expect(link.textContent).toContain("T");
    expect(link.textContent).toContain("user@example.com");
  });

  it("名前をまだ決めていなければ「名前を決める」と出す", () => {
    auth.user = { email: "user@example.com" };
    renderShell();

    const link = screen.getByRole("link", { name: "プロフィール（user@example.com）" });
    expect(link.textContent).toContain("名前を決める");
  });

  it("プロフィールを開いている間は、今いる画面として印を付ける", () => {
    auth.user = { email: "user@example.com" };
    auth.pathname = "/profile";
    renderShell();

    const link = screen.getByRole("link", { name: "プロフィール（user@example.com）" });
    expect(link.getAttribute("aria-current")).toBe("page");
  });
});
