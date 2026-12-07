import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useAiLines, waitingCueId } from "@/lib/aiLines";
import { ApiError, type SubtitleCue } from "@/lib/api";

type Line = { cue_id: string };

const cues = [{ id: "a", start_ms: 0, end_ms: 1000, text: "Hello." }] as SubtitleCue[];
const currentIndexRef = { current: null };
const list = async () => [] as Line[];
const describeError = (error: unknown) => (error instanceof Error ? error.message : "失敗");
const onUsed = () => {};

function renderLines(generate: (sourceId: string, cueIds: string[]) => Promise<Line[]>) {
  return renderHook(() =>
    useAiLines<Line>({ enabled: true, sourceId: "s", cues, currentIndexRef, list, generate, describeError, onUsed }),
  );
}

afterEach(() => {
  vi.useRealTimers();
});

describe("useAiLines の待ちとエラー（issue #68）", () => {
  it("AI が混み合ったときは待ちにし、エラーの文（赤い枠）は出さない", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const generate = vi
      .fn()
      .mockRejectedValueOnce(new ApiError("AI_RATE_LIMITED", "混み合い", 429))
      .mockResolvedValueOnce([{ cue_id: "a" }]);
    const { result } = renderLines(generate);

    await waitFor(() => expect(result.current.waiting).toBe(true));
    expect(result.current.notice).toBeNull();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(15_000);
    });
    await waitFor(() => expect(result.current.items.has("a")).toBe(true));
    expect(result.current.waiting).toBe(false);
    expect(result.current.notice).toBeNull();
  });

  it("本当に失敗したときは、待ちにせずエラーの文を出す", async () => {
    const generate = vi.fn().mockRejectedValue(new ApiError("AI_QUOTA_EXCEEDED", "今日の上限に達しました。", 429));
    const { result } = renderLines(generate);

    await waitFor(() => expect(result.current.notice).toBe("今日の上限に達しました。"));
    expect(result.current.waiting).toBe(false);
  });
});

describe("waitingCueId", () => {
  it("待っているものの、頼んでいる最初の行を選ぶ。どれも待っていなければ null", () => {
    expect(waitingCueId(new Set(["c", "d"]), new Set(["x"]))).toBe("c");
    expect(waitingCueId(null, new Set(["x", "y"]))).toBe("x");
    expect(waitingCueId(null, null)).toBeNull();
    expect(waitingCueId(new Set(), null)).toBeNull();
  });
});
