import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { AiUsageCounter } from "@/components/AiUsageCounter";

function renderCount(used: number, limit = 800) {
  render(<AiUsageCounter usage={{ date: "2026-12-06", used, limit, remaining: limit - used }} />);
  return screen.getByText(`AI ${used}/${limit}`).closest("p");
}

afterEach(cleanup);

describe("AiUsageCounter", () => {
  it("回数を短く出し、読み上げには元の文を渡す", () => {
    const count = renderCount(12);
    expect(count?.className).toBe("ai-usage");
    expect(screen.getByText("今日の AI 使用: 12 / 800 回")).toBeTruthy();
  });

  it("上限の 8 割から色を変え、上限に達したら赤にする", () => {
    expect(renderCount(639)?.className).toBe("ai-usage");
    cleanup();
    expect(renderCount(640)?.className).toBe("ai-usage is-near");
    cleanup();
    expect(renderCount(800)?.className).toBe("ai-usage is-full");
  });
});
