import { describe, expect, it } from "vitest";

import { countChars, displayNameError, initialOf, shortDate } from "@/lib/profile";

describe("表示名の確かめ（issue #76）", () => {
  it("前後の空白を除いて 1〜20 文字なら通す", () => {
    expect(displayNameError("山田 太郎")).toBeNull();
    expect(displayNameError("  taro  ")).toBeNull();
    expect(displayNameError("あ".repeat(20))).toBeNull();
  });

  it("空・長すぎる・改行入りは、バックエンドと同じ言葉で止める", () => {
    expect(displayNameError("")).toBe("名前を入力してください。");
    expect(displayNameError("   ")).toBe("名前を入力してください。");
    expect(displayNameError("あ".repeat(21))).toBe("名前は 20 文字以内にしてください。");
    expect(displayNameError("山田\n太郎")).toBe("名前に使えない文字が含まれています。");
  });

  it("絵文字を 2 文字と数えない", () => {
    expect(countChars("🐻")).toBe(1);
    expect(displayNameError("🐻".repeat(20))).toBeNull();
  });
});

describe("表示の小道具", () => {
  it("頭文字は最初の 1 文字で、英字は大文字にする", () => {
    expect(initialOf("山田")).toBe("山");
    expect(initialOf(" taro")).toBe("T");
  });

  it("日付を月/日にする", () => {
    expect(shortDate("2026-12-07")).toBe("12/7");
    expect(shortDate("2026-11-03")).toBe("11/3");
  });
});
