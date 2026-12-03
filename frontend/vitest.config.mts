import { fileURLToPath } from "node:url";

import { defineConfig } from "vitest/config";

// フロントエンドの自動テスト（issue #57 で導入）。画面の部品は jsdom の上で描いて確かめる。
export default defineConfig({
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
