import { defineConfig, devices } from "@playwright/test";

// 動いている stg を相手に、大事な流れを 1 本だけ通しで確かめる（issue #40）。
// 相手は E2E_BASE_URL で変えられる。指定が無ければ stg。
export default defineConfig({
  testDir: "./tests",
  // 1 本の中で、Render の起動（約 1 分）、字幕の取り込み、辞書を待つ。余裕をみて 5 分。
  timeout: 5 * 60 * 1000,
  expect: { timeout: 30 * 1000 },
  // 1 つのテスト用アカウントを使うので、同時には走らせない。
  workers: 1,
  fullyParallel: false,
  // 失敗したら、やり直さずに止める。辞書や保存を何度も呼ばないため。
  retries: 0,
  forbidOnly: !!process.env.CI,
  // HTML のレポートと trace は作らない。入力の操作が記録され、パスワードが残るため。
  reporter: "list",
  use: {
    baseURL: process.env.E2E_BASE_URL || "https://pbl-individual-stg.vercel.app",
    trace: "off",
    video: "off",
    // 失敗したときの画面だけ手元に残す。test-results/ の error-context.md には入力欄の値（パスワードも）が書かれるので、
    // CI では画面の写真（.png）だけをアップロードする。
    screenshot: "only-on-failure",
    navigationTimeout: 90 * 1000,
    actionTimeout: 30 * 1000,
    locale: "ja-JP",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
