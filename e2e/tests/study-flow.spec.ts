import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

// 大事な流れを 1 本だけ、本物の stg で通しで確かめる（issue #40）。
// ログイン → 字幕ファイルを取り込む → 学習画面を開く → 単語を押して意味を出す → 単語帳に保存 → 単語帳に出る。
// ログインは本物の Neon Auth、辞書も本物を使う。カタカナと日本語訳はオンにしない（AI の回数を使わないため）。

// Secrets に貼るとき、末尾に改行や空白が入りやすい。前後の空白は外して使う。
const EMAIL = (process.env.E2E_USER_EMAIL ?? "").trim();
const PASSWORD = (process.env.E2E_USER_PASSWORD ?? "").trim();

// 自分で書いた短い英文の字幕。この名前が、取り込んだ字幕の表示名になる。
const SUBTITLE_FILE = path.join(__dirname, "..", "fixtures", "e2e-sample.srt");
const SUBTITLE_TITLE = "e2e-sample.srt";
const WORD = "window";
const SENTENCE = "Please open the window.";

// Render の無料プランは止まっていると起動に約 1 分かかる。API を待つ所は 2 分まで待つ。
const API_TIMEOUT = 2 * 60 * 1000;

type Cleanup = { apiBase: string | null; sourceId: string | null; vocabularyId: string | null };

test.skip(!EMAIL || !PASSWORD, "E2E_USER_EMAIL と E2E_USER_PASSWORD が無いので、E2E をスキップします");

test("字幕ファイルを取り込み、単語を単語帳に保存できる", async ({ page }) => {
  const cleanup: Cleanup = { apiBase: null, sourceId: null, vocabularyId: null };
  try {
    await test.step("ログインする", async () => {
      await page.goto("/auth/sign-in");
      await page.getByLabel("メールアドレス").fill(EMAIL);
      await page.getByLabel("パスワード").fill(PASSWORD);
      const listed = page.waitForResponse(
        (response) => new URL(response.url()).pathname === "/api/sources" && response.request().method() === "GET",
        { timeout: API_TIMEOUT },
      );
      await page.getByRole("button", { name: "ログインする" }).click();
      // ログインに失敗したら、赤い帯の文をそのまま失敗の理由にして、すぐ止める。
      // Next.js の画面移動の読み上げ欄も role="alert" なので、アプリの赤い帯だけを見る。
      const failure = page.locator(".notice-error");
      await expect(page.getByRole("heading", { name: "取り込んだ字幕" }).or(failure)).toBeVisible({ timeout: 60 * 1000 });
      if (await failure.isVisible()) {
        throw new Error(`ログインできませんでした: ${await failure.innerText()}`);
      }
      await expect(page).toHaveURL((url) => url.pathname === "/");
      await waitForAppReady(page);
      // トップが一覧を取りに行く。ここで Render が起きる。
      // API の住所（Render）は画面の中に埋め込まれているので、この呼び出し先から知る。
      const response = await listed;
      cleanup.apiBase = new URL(response.url()).origin;
      if (!response.ok()) {
        // 起きている途中の Render は、502 などを返すことがある。ヘルスチェックが通るまで待つ。
        // 画面は、このあとの「前の回の残りを片付ける」で読み直す。
        await expect
          .poll(
            async () => {
              try {
                return (await page.request.get(`${cleanup.apiBase}/api/health`, { timeout: 30 * 1000 })).status();
              } catch {
                return 0;
              }
            },
            { message: "API（Render）が起動しませんでした", timeout: API_TIMEOUT, intervals: [5 * 1000] },
          )
          .toBe(200);
      }
    });

    // 前に途中で止まった回の残りがあれば、先に片付ける（保存済みになって、保存の確認ができなくなるため）。
    await removeLeftovers(page, cleanup);

    await test.step("字幕ファイルを取り込む", async () => {
      await page.locator("#subtitle-file").setInputFiles(SUBTITLE_FILE);
      const imported = page.waitForResponse(
        (response) => new URL(response.url()).pathname === "/api/sources/files" && response.request().method() === "POST",
        { timeout: API_TIMEOUT },
      );
      await page.getByRole("button", { name: "ファイルを取り込む" }).click();
      const response = await imported;
      expect(response.status()).toBe(201);
      cleanup.sourceId = ((await response.json()) as { id: string }).id;
      await expect(page.getByRole("status").filter({ hasText: "件の字幕を保存しました" })).toBeVisible();
    });

    await test.step("学習画面を開く", async () => {
      await page.getByRole("link", { name: "学習を始める" }).click();
      await expect(page).toHaveURL(new RegExp(`/study/${cleanup.sourceId}$`));
      await expect(page.getByText(SENTENCE).first()).toBeVisible({ timeout: API_TIMEOUT });
      // AI の回数を使わないよう、カタカナと日本語訳がオフであることを確かめる（新しいブラウザでは最初はオフ）。
      await expect(page.getByRole("switch", { name: "カタカナ" })).toHaveAttribute("aria-checked", "false");
      await expect(page.getByRole("switch", { name: "日本語訳" })).toHaveAttribute("aria-checked", "false");
    });

    const popup = page.getByRole("dialog");
    await test.step("単語を押して意味を出す", async () => {
      await page.getByRole("button", { name: WORD, exact: true }).first().click();
      await expect(popup.getByRole("heading", { name: WORD })).toBeVisible();
      // 日本語の意味（英和辞書）か、英語の説明（外部の辞書）のどちらかが出ること。
      await expect(popup.locator(".japanese-meanings li, .meanings li").first()).toBeVisible({ timeout: API_TIMEOUT });
    });

    await test.step("単語帳に保存する", async () => {
      // 一時的: 保存を止めると E2E が失敗することを確かめる（確かめたら revert する）
      await page.route((url) => url.pathname === "/api/vocabulary", (route) =>
        route.request().method() === "POST" ? route.abort() : route.continue(),
      );
      const saved = page.waitForResponse(
        (response) => new URL(response.url()).pathname === "/api/vocabulary" && response.request().method() === "POST",
        { timeout: API_TIMEOUT },
      );
      await popup.getByRole("button", { name: "単語帳に保存" }).click();
      const response = await saved;
      expect(response.status()).toBe(201);
      cleanup.vocabularyId = ((await response.json()) as { id: string }).id;
      await expect(popup.getByRole("status").filter({ hasText: "単語帳に保存しました。" })).toBeVisible();
      await expect(popup.getByRole("button", { name: "保存済み" })).toBeVisible();
    });

    await test.step("単語帳に出ていることを確かめる", async () => {
      await page.goto("/vocabulary");
      const item = page.locator(".vocabulary-item").filter({ hasText: SENTENCE });
      await expect(item.locator(".vocabulary-word")).toHaveText(WORD, { timeout: API_TIMEOUT });
    });
  } finally {
    // 成功しても失敗しても、取り込んだ字幕と保存した単語を消す。
    await removeCreated(page, cleanup);
  }
});

/**
 * 左のメニューが出るまで待つ。画面はログインの情報を読み終えると、メニュー付きの形に組み直し、
 * そのとき中の画面の状態（取り込みの結果の帯など）が消える。読み終わる前に操作すると、結果を見失うため。
 */
async function waitForAppReady(page: Page): Promise<void> {
  await expect(page.getByRole("button", { name: "ログアウト" })).toBeVisible({ timeout: 60 * 1000 });
}

/** API に渡す通行証（JWT）を、画面と同じやり方（/api/auth/token）で取る。ログインの Cookie はブラウザのものを使う。 */
async function accessToken(page: Page): Promise<string> {
  const response = await page.request.get("/api/auth/token");
  expect(response.ok(), "通行証を取れませんでした").toBe(true);
  const body = (await response.json()) as { token?: string };
  expect(body.token, "通行証が空でした").toBeTruthy();
  return body.token as string;
}

async function callApi(page: Page, apiBase: string, method: "GET" | "DELETE", apiPath: string) {
  const token = await accessToken(page);
  return page.request.fetch(`${apiBase}${apiPath}`, {
    method,
    headers: { Authorization: `Bearer ${token}` },
    timeout: API_TIMEOUT,
  });
}

async function removeLeftovers(page: Page, cleanup: Cleanup): Promise<void> {
  await test.step("前の回の残りを片付ける", async () => {
    const apiBase = cleanup.apiBase;
    expect(apiBase, "API の住所がわかりませんでした").not.toBeNull();
    const words = (await (await callApi(page, apiBase!, "GET", "/api/vocabulary")).json()) as {
      items: { id: string; word: string; source_sentence: string | null }[];
    };
    for (const item of words.items.filter((i) => i.word === WORD && i.source_sentence === SENTENCE)) {
      await callApi(page, apiBase!, "DELETE", `/api/vocabulary/${item.id}`);
    }
    const sources = (await (await callApi(page, apiBase!, "GET", "/api/sources")).json()) as {
      items: { id: string; title: string | null }[];
    };
    for (const source of sources.items.filter((s) => s.title === SUBTITLE_TITLE)) {
      await deleteSource(page, apiBase!, source.id);
    }
    // 片付けた結果を画面にも反映する。
    await page.reload();
    await waitForAppReady(page);
  });
}

async function removeCreated(page: Page, cleanup: Cleanup): Promise<void> {
  if (cleanup.apiBase === null) {
    return;
  }
  await test.step("取り込んだ字幕と保存した単語を消す", async () => {
    if (cleanup.vocabularyId !== null) {
      const response = await callApi(page, cleanup.apiBase!, "DELETE", `/api/vocabulary/${cleanup.vocabularyId}`);
      expect(response.status(), "保存した単語を消せませんでした").toBe(200);
    }
    if (cleanup.sourceId !== null) {
      await deleteSource(page, cleanup.apiBase!, cleanup.sourceId);
    }
  });
}

async function deleteSource(page: Page, apiBase: string, sourceId: string): Promise<void> {
  const response = await callApi(page, apiBase, "DELETE", `/api/sources/${sourceId}`);
  if (response.status() === 405) {
    // 字幕を消す API（issue #40 で追加）が、まだ stg に入っていない。消せなくても、流れの確認は失敗にしない。
    // 次の回の「前の回の残りを片付ける」で消える。
    test.info().annotations.push({
      type: "warning",
      description: "stg に字幕を消す API がまだ無いので、取り込んだ字幕を消せませんでした",
    });
    return;
  }
  expect(response.status(), "取り込んだ字幕を消せませんでした").toBe(200);
}
