import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ReviewView } from "@/components/ReviewView";
import { VocabularyList } from "@/components/VocabularyList";
import type { VocabularyItem } from "@/lib/api";

// 単語帳の中身は、テストごとに差し替える（API は呼ばない）。
const vocabulary = vi.hoisted(() => ({
  items: [] as VocabularyItem[],
  loading: false,
  error: null as string | null,
  refresh: async () => undefined,
}));

vi.mock("@/components/VocabularyProvider", () => ({
  useVocabulary: () => vocabulary,
}));

const ITEM: VocabularyItem = {
  id: "item-1",
  word: "dedicate",
  definition: "捧げる",
  pronunciation: null,
  source_sentence: "And if you don't dedicate it 100%",
  source_id: "source-1",
  cue_id: "cue-1",
  created_at: "2026-11-29T00:00:00Z",
  review_status: "unknown",
  last_reviewed_at: null,
};

// テストが途中で失敗しても、次のテストに状態を持ち越さないよう、毎回すべて元に戻す。
afterEach(() => {
  cleanup();
  vocabulary.items = [];
  vocabulary.loading = false;
  vocabulary.error = null;
});

function expectTopButton() {
  const link = screen.getByRole("link", { name: "トップで字幕を選ぶ" });
  expect(link.getAttribute("href")).toBe("/");
  expect(link.classList.contains("button-primary")).toBe(true);
}

function stepTexts() {
  return screen.getAllByRole("listitem").map((item) => item.textContent);
}

describe("単語帳と復習が空のときの案内（issue #59）", () => {
  it("単語帳が空なら、見出しと 3 つの手順と、トップへの緑のボタンを出す", () => {
    render(<VocabularyList />);
    expect(screen.getByRole("heading", { name: "単語帳はまだ空です" })).toBeTruthy();
    expect(stepTexts()).toEqual(["字幕を選ぶトップで取り込む", "単語を押す学習画面の字幕で", "保存する「単語帳に保存」"]);
    expectTopButton();
  });

  it("復習する単語が無ければ、同じ形の案内とトップへのボタンを出す", () => {
    render(<ReviewView />);
    expect(screen.getByRole("heading", { name: "復習する単語がまだありません" })).toBeTruthy();
    expect(stepTexts()).toHaveLength(3);
    expectTopButton();
  });

  it("単語が 1 語でもあれば、単語帳は案内を出さず、これまでどおり単語を並べる", () => {
    vocabulary.items = [ITEM];
    render(<VocabularyList />);
    expect(screen.queryByRole("heading", { name: "単語帳はまだ空です" })).toBeNull();
    expect(screen.queryByRole("link", { name: "トップで字幕を選ぶ" })).toBeNull();
    expect(screen.getByText("dedicate")).toBeTruthy();
  });

  it("単語が 1 語でもあれば、復習は案内を出さず、カードを出す", () => {
    vocabulary.items = [ITEM];
    render(<ReviewView />);
    expect(screen.queryByRole("heading", { name: "復習する単語がまだありません" })).toBeNull();
    expect(screen.queryByRole("link", { name: "トップで字幕を選ぶ" })).toBeNull();
    expect(screen.getAllByText("dedicate").length).toBeGreaterThan(0);
  });

  it("読み込み中は、空の案内を出さない", () => {
    vocabulary.loading = true;
    render(<VocabularyList />);
    expect(screen.queryByRole("heading", { name: "単語帳はまだ空です" })).toBeNull();
  });

  it("一覧を取れなかったときは、空の案内を出さず、理由を出す", () => {
    // 取れなかっただけで、単語が無いとは限らない。「まだ空です」と出すと、消えたと勘違いされるため。
    vocabulary.error = "単語帳を読み込めませんでした。ページを再読み込みしてください。";
    render(<VocabularyList />);
    expect(screen.queryByRole("heading", { name: "単語帳はまだ空です" })).toBeNull();
    expect(screen.queryByRole("link", { name: "トップで字幕を選ぶ" })).toBeNull();
    expect(screen.getByRole("alert").textContent).toBe(vocabulary.error);
  });
});
