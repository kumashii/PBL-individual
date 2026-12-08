import type { Metadata } from "next";
import type { ReactNode } from "react";

import { AppShell } from "@/components/AppShell";
import { ProfileProvider } from "@/components/ProfileProvider";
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
        {/* メニューは全画面で同じにする。保存済みの単語数と表示名を、どの画面からも見られるようにするため。 */}
        <VocabularyProvider>
          <ProfileProvider>
            <AppShell>{children}</AppShell>
          </ProfileProvider>
        </VocabularyProvider>
      </body>
    </html>
  );
}
