import type { Metadata } from "next";
import type { ReactNode } from "react";

import { AppHeader } from "@/components/AppHeader";
import { VocabularyProvider } from "@/components/VocabularyProvider";

import "./globals.css";

export const metadata: Metadata = {
  title: "英語字幕学習アプリ",
  description: "英語字幕で単語とリスニングを学ぶ",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ja">
      <body>
        {/* ヘッダーは全画面で同じにする。保存済みの単語数を、どの画面からも見られるようにするため。 */}
        <VocabularyProvider>
          <AppHeader />
          {children}
        </VocabularyProvider>
      </body>
    </html>
  );
}
