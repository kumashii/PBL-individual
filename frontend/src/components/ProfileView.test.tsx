import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ProfileView, niceTop } from "@/components/ProfileView";
import { ApiError, type Profile } from "@/lib/api";

const api = vi.hoisted(() => ({
  getProfile: vi.fn(),
  updateDisplayName: vi.fn(),
  updateAvatar: vi.fn(),
  setDisplayName: vi.fn(),
  setAvatar: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  getProfile: api.getProfile,
  updateDisplayName: api.updateDisplayName,
  updateAvatar: api.updateAvatar,
}));

vi.mock("@/components/ProfileProvider", () => ({
  useProfile: () => ({
    displayName: null,
    avatar: { animal: null, accessory: null },
    loading: false,
    setDisplayName: api.setDisplayName,
    setAvatar: api.setAvatar,
  }),
}));

function weeks(saved: number[]) {
  let total = 0;
  return saved.map((value, index) => {
    total += value;
    return { week_start: `2026-11-${String(index + 2).padStart(2, "0")}`, saved: value, total };
  });
}

function makeProfile(overrides: Partial<Profile> = {}): Profile {
  return {
    email: "user@example.com",
    display_name: null,
    avatar: { animal: null, accessory: null },
    accessories: [
      { key: "ribbon", unlocked: true, requirement_kind: null, requirement_count: 0 },
      { key: "glasses", unlocked: true, requirement_kind: "vocabulary", requirement_count: 30 },
      { key: "headphones", unlocked: false, requirement_kind: "known", requirement_count: 50 },
    ],
    stats: {
      vocabulary_count: 0,
      reviewed_count: 0,
      known_count: 0,
      learning_count: 0,
      unreviewed_count: 0,
      weeks: weeks([0, 0, 0, 0, 0, 0, 0, 0]),
    },
    ...overrides,
  };
}

beforeEach(() => {
  api.getProfile.mockReset();
  api.updateDisplayName.mockReset();
  api.updateAvatar.mockReset();
  api.setDisplayName.mockReset();
  api.setAvatar.mockReset();
});

afterEach(cleanup);

describe("プロフィール画面（issue #76）", () => {
  it("単語も名前もまだ無くても、0 を出して崩れない", async () => {
    api.getProfile.mockResolvedValue(makeProfile());
    render(<ProfileView />);

    expect(await screen.findByText("まだ決めていません")).toBeTruthy();
    expect(screen.getByText("復習した単語").parentElement?.textContent).toBe("復習した単語0語");
    expect(screen.getByText("単語を保存すると、ここに割合が出ます。")).toBeTruthy();
  });

  it("復習した単語の数と内訳を出す", async () => {
    api.getProfile.mockResolvedValue(
      makeProfile({
        display_name: "山田",
        stats: {
          vocabulary_count: 58,
          reviewed_count: 42,
          known_count: 30,
          learning_count: 12,
          unreviewed_count: 16,
          weeks: weeks([3, 7, 5, 0, 9, 12, 8, 14]),
        },
      }),
    );
    render(<ProfileView />);

    expect(await screen.findByText("山田")).toBeTruthy();
    expect(screen.getByText("復習した単語").parentElement?.textContent).toBe("復習した単語42語");
    expect(screen.getByRole("img", { name: "覚えた 30 語、まだ 12 語、まだ答えていない 16 語" })).toBeTruthy();
  });

  it("空の名前は送らずに理由を出す", async () => {
    api.getProfile.mockResolvedValue(makeProfile());
    render(<ProfileView />);

    fireEvent.click(await screen.findByRole("button", { name: "名前を決める" }));
    fireEvent.change(screen.getByLabelText("表示名"), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "保存する" }));

    expect(screen.getByRole("alert").textContent).toBe("名前を入力してください。");
    expect(api.updateDisplayName).not.toHaveBeenCalled();
  });

  it("長すぎる名前は送らずに理由を出す", async () => {
    api.getProfile.mockResolvedValue(makeProfile());
    render(<ProfileView />);

    fireEvent.click(await screen.findByRole("button", { name: "名前を決める" }));
    fireEvent.change(screen.getByLabelText("表示名"), { target: { value: "あ".repeat(21) } });
    fireEvent.click(screen.getByRole("button", { name: "保存する" }));

    expect(screen.getByRole("alert").textContent).toBe("名前は 20 文字以内にしてください。");
    expect(screen.getByText("21 / 20")).toBeTruthy();
    expect(api.updateDisplayName).not.toHaveBeenCalled();
  });

  it("保存したら名前を出し直し、メニューの名前も変える", async () => {
    api.getProfile.mockResolvedValue(makeProfile());
    api.updateDisplayName.mockResolvedValue(makeProfile({ display_name: "山田 太郎" }));
    render(<ProfileView />);

    fireEvent.click(await screen.findByRole("button", { name: "名前を決める" }));
    fireEvent.change(screen.getByLabelText("表示名"), { target: { value: "  山田 太郎 " } });
    fireEvent.click(screen.getByRole("button", { name: "保存する" }));

    await waitFor(() => expect(screen.getByText("保存しました")).toBeTruthy());
    expect(api.updateDisplayName).toHaveBeenCalledWith("山田 太郎");
    expect(api.setDisplayName).toHaveBeenCalledWith("山田 太郎");
    expect(screen.getByText("山田 太郎")).toBeTruthy();
    expect(screen.getByRole("button", { name: "名前を変える" })).toBeTruthy();
  });

  it("読み込めなかったら理由を出す", async () => {
    api.getProfile.mockRejectedValue(new Error("network"));
    render(<ProfileView />);

    expect((await screen.findByRole("alert")).textContent).toContain("プロフィールを読み込めませんでした");
  });
});

describe("アイコンを選ぶ窓（issue #80）", () => {
  async function openDialog() {
    api.getProfile.mockResolvedValue(makeProfile({ display_name: "taro" }));
    render(<ProfileView />);
    fireEvent.click(await screen.findByRole("button", { name: "アイコンを変える" }));
    return screen.getByRole("dialog", { name: "アイコンを選ぶ" });
  }

  it("動物と小物を選んで「これにする」で保存し、メニューの丸も変える", async () => {
    const dialog = await openDialog();
    api.updateAvatar.mockResolvedValue(makeProfile({ display_name: "taro", avatar: { animal: "cat", accessory: "glasses" } }));

    fireEvent.click(within(dialog).getByRole("button", { name: "ネコ" }));
    fireEvent.click(within(dialog).getByRole("tab", { name: "小物" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "メガネ" }));
    expect(within(dialog).getByText("ネコ・メガネ にする")).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "これにする" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(api.updateAvatar).toHaveBeenCalledWith({ animal: "cat", accessory: "glasses" });
    expect(api.setAvatar).toHaveBeenCalledWith({ animal: "cat", accessory: "glasses" });
  });

  it("まだ使えない小物は押せず、条件を出す", async () => {
    const dialog = await openDialog();

    fireEvent.click(within(dialog).getByRole("tab", { name: "小物" }));
    const locked = within(dialog).getByRole("button", { name: /ヘッドホン/ });

    expect((locked as HTMLButtonElement).disabled).toBe(true);
    expect(locked.textContent).toContain("覚えた 50 語");
  });

  it("「やめる」では保存しない", async () => {
    const dialog = await openDialog();

    fireEvent.click(within(dialog).getByRole("button", { name: "ネコ" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "やめる" }));

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(api.updateAvatar).not.toHaveBeenCalled();
  });

  it("Tab で窓の外へ出ず、最後の次は最初に、最初の前は最後に戻る", async () => {
    const dialog = await openDialog();
    const close = within(dialog).getByRole("button", { name: "閉じる" });
    const confirmButton = within(dialog).getByRole("button", { name: "これにする" });

    confirmButton.focus();
    fireEvent.keyDown(confirmButton, { key: "Tab" });
    expect(document.activeElement).toBe(close);

    fireEvent.keyDown(close, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(confirmButton);
  });

  it("Esc で閉じ、保存しない", async () => {
    const dialog = await openDialog();

    fireEvent.keyDown(dialog, { key: "Escape" });

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(api.updateAvatar).not.toHaveBeenCalled();
  });

  it("保存を断られたら、理由を窓の中に出す", async () => {
    const dialog = await openDialog();
    api.updateAvatar.mockRejectedValue(new ApiError("INVALID_REQUEST", "この小物はまだ使えません。", 400));

    fireEvent.click(within(dialog).getByRole("button", { name: "これにする" }));

    expect((await within(dialog).findByRole("alert")).textContent).toBe("この小物はまだ使えません。");
    expect(screen.getByRole("dialog")).toBeTruthy();
  });
});

describe("グラフの目盛り", () => {
  it("上の値を、3 つに分けてきりのよい数にする", () => {
    expect(niceTop(0)).toBe(3);
    expect(niceTop(14)).toBe(15);
    expect(niceTop(58)).toBe(60);
    expect(niceTop(130)).toBe(150);
  });
});
