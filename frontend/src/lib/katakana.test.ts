import { describe, expect, it } from "vitest";

import { placeKanaLabels, splitKanaByLines } from "@/lib/katakana";

describe("placeKanaLabels", () => {
  it("場所に余裕があれば、読みを英語の真ん中に置き、縮めない", () => {
    const { scale, placements } = placeKanaLabels([{ left: 100, right: 200, width: 40 }], 400, 6);
    expect(scale).toBe(1);
    expect(placements[0].x).toBe(130);
  });

  it("長い読みが隣と重なるときは横にずらし、重ならず、欄からはみ出さない", () => {
    // スクショの「it 100%,」（短い英語に長い読み）と、その両隣。
    const items = [
      { left: 0, right: 180, width: 170 },
      { left: 185, right: 240, width: 140 },
      { left: 245, right: 400, width: 90 },
    ];
    const { scale, placements } = placeKanaLabels(items, 420, 6);
    expect(scale).toBe(1);
    placements.forEach((placement, index) => {
      expect(placement.x).toBeGreaterThanOrEqual(0);
      expect(placement.x + items[index].width).toBeLessThanOrEqual(420);
      if (index > 0) {
        expect(placement.x).toBeGreaterThanOrEqual(placements[index - 1].x + items[index - 1].width + 6);
      }
    });
  });

  it("行の右端にある長い読みは、欄の右端を越えないよう左へ戻す", () => {
    const { placements } = placeKanaLabels([{ left: 260, right: 300, width: 120 }], 300, 6);
    expect(placements[0].x).toBe(180);
  });

  it("行に入りきらないときは、その行の読みを横に詰めて欄の中に収める", () => {
    const items = [
      { left: 0, right: 100, width: 200 },
      { left: 110, right: 200, width: 200 },
    ];
    const { scale, placements } = placeKanaLabels(items, 300, 10);
    expect(scale).toBeCloseTo(300 / 410);
    expect(placements[0].x).toBeCloseTo(0);
    expect(placements[1].x + 200 * scale).toBeCloseTo(300);
  });

  it("読みが無い行は何も置かない", () => {
    expect(placeKanaLabels([], 300, 6)).toEqual({ scale: 1, placements: [] });
  });
});

describe("splitKanaByLines", () => {
  it("1 行に収まっていれば、読みをそのまま返す", () => {
    expect(splitKanaByLines("ユアー ノット", [2])).toEqual(["ユアー ノット"]);
  });

  it("折り返したまとまりは、語の数に合わせて読みも行ごとに分ける", () => {
    expect(splitKanaByLines("ユアー ノット ゴウイング トゥ リーチ", [3, 2])).toEqual(["ユアー ノット ゴウイング", "トゥ リーチ"]);
  });

  it("読みの区切りと語の数が合わないときは、読みを全部最初の行に出す", () => {
    expect(splitKanaByLines("イット ワンハンドレッド パーセント", [1, 1])).toEqual(["イット ワンハンドレッド パーセント", ""]);
  });
});
