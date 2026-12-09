import { readFileSync } from "node:fs";
import { join } from "node:path";

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppMark } from "@/components/AppMark";
import { AppShell } from "@/components/AppShell";

// ログインの状態と今の画面は、テストごとに差し替える（Neon Auth には問い合わせない）。
const auth = vi.hoisted(() => ({
  user: null as { email: string } | null,
  pathname: "/",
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
    displayName: null,
    avatar: { animal: null, accessory: null },
    loading: false,
    setDisplayName: () => undefined,
    setAvatar: () => undefined,
  }),
}));

// jsdom の上では import.meta.url が file: にならないので、テストを走らせる場所（frontend）から指す。
const appDir = join(process.cwd(), "src/app");

// 図形を「要素の名前と属性」の並びにする。React の strokeWidth は stroke-width として描かれるので、そのまま比べられる。
function shapes(svg: Element) {
  return Array.from(svg.children).map((el) => ({
    tag: el.tagName.toLowerCase(),
    attrs: Object.fromEntries(Array.from(el.attributes).map((a) => [a.name, a.value])),
  }));
}

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  auth.user = null;
  auth.pathname = "/";
});

describe("アプリのマーク", () => {
  it("タブとホーム画面のアイコン（icon.svg）と同じ絵である", () => {
    const text = readFileSync(join(appDir, "icon.svg"), "utf8");
    const file = new DOMParser().parseFromString(text, "image/svg+xml").documentElement;

    const { container } = render(<AppMark />);
    const mark = container.querySelector("svg")!;

    expect(mark.getAttribute("viewBox")).toBe(file.getAttribute("viewBox"));
    expect(shapes(mark)).toEqual(shapes(file));
    expect(shapes(mark).length).toBeGreaterThan(0);
  });

  it("飾りとして扱い、読み上げない", () => {
    const { container } = render(<AppMark size={20} />);
    const mark = container.querySelector("svg")!;

    expect(mark.getAttribute("aria-hidden")).toBe("true");
    expect(mark.getAttribute("width")).toBe("20");
  });

  it("ホーム画面用の PNG は 180px の正方形で、古いブラウザ用の ICO もある", () => {
    const png = readFileSync(join(appDir, "apple-icon.png"));
    // PNG の幅と高さは、先頭から 16 バイト目と 20 バイト目に 4 バイトずつ入っている。
    expect(png.subarray(1, 4).toString("ascii")).toBe("PNG");
    expect(png.readUInt32BE(16)).toBe(180);
    expect(png.readUInt32BE(20)).toBe(180);

    const ico = readFileSync(join(appDir, "favicon.ico"));
    expect(ico.readUInt16LE(2)).toBe(1); // 1 = アイコン
    const sizes = Array.from({ length: ico.readUInt16LE(4) }, (_, i) => ico.readUInt8(6 + 16 * i));
    expect(sizes).toEqual([16, 32, 48]);
  });
});

describe("ヘッダーとメニューのマーク", () => {
  it("ログインしていないときのヘッダーで、アプリ名の横にマークを出す", () => {
    render(
      <AppShell>
        <p>中身</p>
      </AppShell>,
    );

    const link = screen.getByRole("link", { name: "英語字幕学習アプリ" });
    expect(link.querySelector("svg.app-mark")).not.toBeNull();
  });

  it("メニューのアプリ名の横と、畳んだときのボタンにマークを出す", () => {
    auth.user = { email: "user@example.com" };
    render(
      <AppShell>
        <p>中身</p>
      </AppShell>,
    );

    const title = screen.getByRole("link", { name: "英語字幕学習アプリ" });
    expect(title.querySelector("svg.app-mark")).not.toBeNull();

    const open = screen.getByRole("button", { name: "メニューを開く" });
    expect(open.querySelector(".sidebar-mark-logo svg.app-mark")).not.toBeNull();
    expect(open.textContent).not.toContain("英");
  });
});
