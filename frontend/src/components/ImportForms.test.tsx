import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { formatFileSize, SubtitleFileImportForm } from "@/components/SubtitleFileImportForm";
import { YoutubeImportForm } from "@/components/YoutubeImportForm";

afterEach(cleanup);

function srt(name = "Friends_S01E01.en.srt", size = 48213): File {
  const file = new File(["1\n00:00:01,000 --> 00:00:02,000\nHello\n"], name, { type: "application/x-subrip" });
  // 中身を本当に大きくしなくても、大きさの確認を試せるようにする。
  Object.defineProperty(file, "size", { value: size });
  return file;
}

function renderFileForm(onImport = vi.fn(async () => true), disabled = false) {
  render(<SubtitleFileImportForm disabled={disabled} busy={false} onImport={onImport} />);
  return onImport;
}

function fileInput(): HTMLInputElement {
  return document.querySelector("#subtitle-file") as HTMLInputElement;
}

function submitButton() {
  return screen.getByRole("button", { name: "ファイルを取り込む" }) as HTMLButtonElement;
}

function pick(file: File) {
  fireEvent.change(fileInput(), { target: { files: [file] } });
}

function drop(file: File) {
  fireEvent.drop(screen.getByTestId("file-drop"), { dataTransfer: { files: [file] } });
}

describe("字幕ファイルから取り込むカード（issue #61）", () => {
  it("何も選んでいないときは、ドロップの案内と「ファイルを選ぶ」を出し、取り込むボタンは押せない", () => {
    renderFileForm();
    expect(screen.getByText("ここにファイルをドロップ")).toBeTruthy();
    expect(screen.getByRole("button", { name: "ファイルを選ぶ" })).toBeTruthy();
    expect(screen.getByText(".srt / .vtt、UTF-8、2MB まで")).toBeTruthy();
    expect(submitButton().disabled).toBe(true);
  });

  it("「ファイルを選ぶ」を押すと、ファイルを選ぶ画面を開く", () => {
    renderFileForm();
    const click = vi.spyOn(fileInput(), "click");
    fireEvent.click(screen.getByRole("button", { name: "ファイルを選ぶ" }));
    expect(click).toHaveBeenCalledTimes(1);
  });

  it("ファイルを選ぶと、名前と大きさと「選び直す」を出し、取り込むボタンを押せる", () => {
    renderFileForm();
    pick(srt());
    expect(screen.getByText("Friends_S01E01.en.srt")).toBeTruthy();
    expect(screen.getByText("47 KB")).toBeTruthy();
    expect(screen.getByRole("button", { name: "選び直す" })).toBeTruthy();
    expect(screen.getByTestId("file-drop").classList.contains("is-selected")).toBe(true);
    expect(submitButton().disabled).toBe(false);
  });

  it("ドロップしても、選んだときと同じように出る", () => {
    renderFileForm();
    drop(srt("Lecture.vtt", 1200));
    expect(screen.getByText("Lecture.vtt")).toBeTruthy();
    expect(screen.getByText("1 KB")).toBeTruthy();
    expect(submitButton().disabled).toBe(false);
  });

  it("ドラッグ中は枠を青くし、文を変える", () => {
    renderFileForm();
    fireEvent.dragOver(screen.getByTestId("file-drop"));
    expect(screen.getByTestId("file-drop").classList.contains("is-dragging")).toBe(true);
    expect(screen.getByText("ここで離すと選べます")).toBeTruthy();
  });

  it("形式が違うファイルは、その場で枠の中にエラーを出し、取り込めない", () => {
    renderFileForm();
    drop(srt("Friends_S01E01.en.ass"));
    expect(screen.getByRole("alert").textContent).toBe("対応していない形式です。.srt または .vtt のファイルを選んでください。");
    expect(screen.getByTestId("file-drop").classList.contains("is-error")).toBe(true);
    expect(submitButton().disabled).toBe(true);
  });

  it("大きすぎるファイルは、その場で枠の中にエラーを出し、取り込めない", () => {
    renderFileForm();
    pick(srt("Movie.en.srt", 2 * 1024 * 1024 + 1));
    expect(screen.getByRole("alert").textContent).toBe("ファイルが大きすぎます。2MB 以下のファイルを選んでください。");
    expect(screen.getByText("2.0 MB")).toBeTruthy();
    expect(submitButton().disabled).toBe(true);
  });

  it("エラーのあとに正しいファイルを選び直すと、エラーが消えて取り込める", () => {
    renderFileForm();
    pick(srt("Friends_S01E01.en.ass"));
    pick(srt());
    expect(screen.queryByRole("alert")).toBeNull();
    expect(submitButton().disabled).toBe(false);
  });

  it("取り込むと、選んだファイルを渡し、成功したら最初の状態に戻す", async () => {
    const onImport = renderFileForm();
    const file = srt();
    pick(file);
    fireEvent.click(submitButton());
    expect(onImport).toHaveBeenCalledWith(file);
    await waitFor(() => expect(screen.getByText("ここにファイルをドロップ")).toBeTruthy());
    expect(submitButton().disabled).toBe(true);
  });

  it("取り込みに失敗したら、選んだファイルを残す", async () => {
    renderFileForm(vi.fn(async () => false));
    pick(srt());
    fireEvent.click(submitButton());
    await waitFor(() => expect(submitButton().disabled).toBe(false));
    expect(screen.getByText("Friends_S01E01.en.srt")).toBeTruthy();
  });

  it("ほかの取り込み中（disabled）は、ドロップしても選ばない", () => {
    renderFileForm(vi.fn(async () => true), true);
    drop(srt());
    expect(screen.queryByText("Friends_S01E01.en.srt")).toBeNull();
  });

  it("下の説明文（ドラマや映画の字幕…）と、見出しの下の条件の文は出さない", () => {
    renderFileForm();
    expect(screen.getByRole("heading", { name: "字幕ファイルから" })).toBeTruthy();
    expect(screen.queryByText(/ドラマや映画の字幕/)).toBeNull();
    expect(screen.queryByText("字幕ファイル（.srt / .vtt、UTF-8、2MB まで）")).toBeNull();
  });
});

describe("YouTube の動画から取り込むカード（issue #61）", () => {
  function renderYoutube(onImport = vi.fn(async () => true)) {
    render(<YoutubeImportForm disabled={false} busy={false} onImport={onImport} />);
    return onImport;
  }

  it("見出しは 1 段で、「または動画 ID」と下の説明文を出さない", () => {
    renderYoutube();
    expect(screen.getByRole("heading", { name: "YouTube の動画から" })).toBeTruthy();
    expect(screen.queryByText(/動画 ID/)).toBeNull();
    expect(screen.queryByText(/英語の字幕がある動画だけ/)).toBeNull();
  });

  it("入力欄は読み上げでは「YouTube の URL」と分かり、動画 ID だけを入れても、そのまま渡す", () => {
    const onImport = renderYoutube();
    const input = screen.getByLabelText("YouTube の URL");
    const button = screen.getByRole("button", { name: "字幕を取り込む" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    fireEvent.change(input, { target: { value: " 8R-sWjGS6GM " } });
    expect(button.disabled).toBe(false);
    fireEvent.click(button);
    expect(onImport).toHaveBeenCalledWith("8R-sWjGS6GM");
  });
});

describe("formatFileSize", () => {
  it("1 MB 未満は KB（1 KB 未満も 1 KB）、1 MB 以上は小数 1 桁の MB にする", () => {
    expect(formatFileSize(10)).toBe("1 KB");
    expect(formatFileSize(48213)).toBe("47 KB");
    expect(formatFileSize(2.6 * 1024 * 1024)).toBe("2.6 MB");
  });
});
