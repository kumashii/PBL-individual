"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { listVocabulary, type VocabularyItem } from "@/lib/api";
import { authClient } from "@/lib/auth/client";

type VocabularyState = {
  items: VocabularyItem[];
  loading: boolean;
  error: string | null;
  /** 保存や削除のあとに呼び、一覧を取り直す。 */
  refresh: () => Promise<void>;
};

const VocabularyContext = createContext<VocabularyState | null>(null);

/**
 * 単語帳の一覧を、画面をまたいで 1 か所で持つ。
 * ヘッダーの件数、学習画面の「保存済み」、単語帳画面が同じ一覧を見るので、どこで保存・削除しても表示がそろう。
 * 単一利用者の MVP で件数も多くないため、件数専用の API は作らず一覧の長さを使う。
 */
export function VocabularyProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<VocabularyItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // 単語帳はその人の分だけ（issue #37）。ログインしていない間（ログイン画面）は読みに行かない。
  const session = authClient.useSession();
  const userId = session.data?.user.id ?? null;

  const refresh = useCallback(async () => {
    if (userId === null) {
      setItems([]);
      setError(null);
      setLoading(false);
      return;
    }
    try {
      setItems(await listVocabulary());
      setError(null);
    } catch {
      setError("単語帳を読み込めませんでした。ページを再読み込みしてください。");
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    if (session.isPending) {
      return;
    }
    void refresh();
  }, [refresh, session.isPending]);

  const value = useMemo(() => ({ items, loading, error, refresh }), [items, loading, error, refresh]);
  return <VocabularyContext.Provider value={value}>{children}</VocabularyContext.Provider>;
}

export function useVocabulary(): VocabularyState {
  const value = useContext(VocabularyContext);
  if (value === null) {
    throw new Error("useVocabulary は VocabularyProvider の中で使う");
  }
  return value;
}
