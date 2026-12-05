import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CueList, WAITING_MESSAGE } from "@/components/CueList";
import type { KatakanaLine, SubtitleCue } from "@/lib/api";

const TEXT = "And if you don't dedicate it 100%, you're not going to reach the level that you want.";

const cue = { id: "cue-1", start_ms: 82000, end_ms: 90000, text: TEXT } as SubtitleCue;

function chunk(part: string, kana: string) {
  const start = TEXT.indexOf(part);
  return { start, end: start + part.length, kana };
}

const reading = {
  cue_id: "cue-1",
  status: "ok",
  chunks: [
    chunk("And if you don't dedicate", "アン イフ ユー ドント デディケイト"),
    chunk("it 100%,", "イット ワンハンドレッドパーセント"),
    chunk("you're not going to reach", "ユアー ノット ゴウイング トゥ リーチ"),
    chunk("the level that you want.", "ザ レベル ザット ユー ウォント"),
  ],
} as KatakanaLine;

function renderList(showKana: boolean, onWordClick = vi.fn()) {
  render(
    <CueList
      cues={[cue]}
      currentIndex={null}
      onWordClick={onWordClick}
      showKana={showKana}
      readings={new Map([[cue.id, reading]])}
    />,
  );
  return onWordClick;
}

// 英文の部分だけを取り出す（読みの層は除く）。
function englishText() {
  const paragraph = document.querySelector(".cue-text");
  const copy = paragraph?.cloneNode(true) as HTMLElement;
  copy.querySelectorAll(".kana-label").forEach((label) => label.remove());
  return copy.textContent;
}

function wordButtons() {
  return screen.getAllByRole("button").map((button) => button.textContent);
}

afterEach(cleanup);

describe("CueList のカタカナ読み（issue #57）", () => {
  it("読みをオンにしても、英文の中身と押せる単語は、オフのときと同じ", () => {
    renderList(false);
    const textOff = englishText();
    const wordsOff = wordButtons();
    cleanup();

    renderList(true);
    expect(englishText()).toBe(TEXT);
    expect(englishText()).toBe(textOff);
    expect(wordButtons()).toEqual(wordsOff);
  });

  it("読みをオンにしても <ruby> を使わず、英文の幅を読みで広げない", () => {
    renderList(true);
    expect(document.querySelector("ruby")).toBeNull();
    expect(document.querySelectorAll(".kana-chunk")).toHaveLength(4);
  });

  it("読みをオンにしても、単語を押すと、その単語で意味を引く", () => {
    const onWordClick = renderList(true);
    fireEvent.click(screen.getByRole("button", { name: "dedicate" }));
    expect(onWordClick).toHaveBeenCalledWith("dedicate", cue);
  });
});

describe("CueList の待ち表示（issue #68）", () => {
  const cues = [
    { id: "a", start_ms: 0, end_ms: 1000, text: "Small steps add up." },
    { id: "b", start_ms: 1000, end_ms: 2000, text: "You won't see it." },
  ] as SubtitleCue[];

  it("読みと訳の両方が待っていても、待っていることは 1 行にだけ 1 つ出す", () => {
    render(
      <CueList
        cues={cues}
        currentIndex={null}
        onWordClick={vi.fn()}
        showKana
        readings={new Map()}
        pendingIds={new Set(["a", "b"])}
        showTranslation
        translations={new Map()}
        translationPendingIds={new Set(["a", "b"])}
        waitingCueId="a"
      />,
    );

    const waiting = screen.getAllByText(WAITING_MESSAGE);
    expect(waiting).toHaveLength(1);
    expect(waiting[0].getAttribute("role")).toBe("status");
    expect(waiting[0].closest("li")?.textContent).toContain("Small steps add up.");
    // 待っている行では「作っています…」を重ねて出さない。ほかの行はこれまでどおり。
    expect(screen.getAllByText("読みを作っています…")).toHaveLength(1);
    expect(screen.getAllByText("訳を作っています…")).toHaveLength(1);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("待っていないときは、待ちの文を出さない", () => {
    render(
      <CueList
        cues={cues}
        currentIndex={null}
        onWordClick={vi.fn()}
        showTranslation
        translations={new Map()}
        translationPendingIds={new Set(["a"])}
      />,
    );

    expect(screen.queryByText(WAITING_MESSAGE)).toBeNull();
    expect(screen.getByText("訳を作っています…")).toBeTruthy();
  });
});
