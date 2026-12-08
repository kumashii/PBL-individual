import { afterEach, describe, expect, it, vi } from "vitest";

import { getProfile } from "@/lib/api";

vi.mock("@/lib/auth/client", () => ({
  getAccessToken: async () => "token",
}));

afterEach(() => {
  vi.unstubAllGlobals();
});

const stats = {
  vocabulary_count: 0,
  reviewed_count: 0,
  known_count: 0,
  learning_count: 0,
  unreviewed_count: 0,
  weeks: [],
};

describe("プロフィールの答えをそろえる（issue #80）", () => {
  it("アイコンを返さない古い API でも、未設定として埋める", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ email: "a@example.com", display_name: null, stats }), { status: 200 })),
    );

    const profile = await getProfile();

    expect(profile.avatar).toEqual({ animal: null, accessory: null });
    expect(profile.accessories).toEqual([]);
  });

  it("アイコンを返す API なら、そのまま使う", async () => {
    const body = {
      email: "a@example.com",
      display_name: null,
      avatar: { animal: "cat", accessory: "ribbon" },
      accessories: [{ key: "ribbon", unlocked: true, requirement_kind: null, requirement_count: 0 }],
      stats,
    };
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })));

    const profile = await getProfile();

    expect(profile.avatar).toEqual({ animal: "cat", accessory: "ribbon" });
    expect(profile.accessories).toHaveLength(1);
  });
});
