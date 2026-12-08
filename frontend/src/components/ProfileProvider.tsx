"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { getProfile } from "@/lib/api";
import { authClient } from "@/lib/auth/client";

type ProfileState = {
  /** 本人が決めた表示名。まだ決めていなければ null。 */
  displayName: string | null;
  loading: boolean;
  /** プロフィール画面で保存したあとに呼び、メニューの名前をすぐに変える。 */
  setDisplayName: (name: string | null) => void;
};

const ProfileContext = createContext<ProfileState | null>(null);

/**
 * 表示名を、画面をまたいで 1 か所で持つ（issue #76）。
 * メニューの一番下に名前を出すので、プロフィール画面で保存したら、移らなくてもメニューの名前が変わるようにする。
 */
export function ProfileProvider({ children }: { children: ReactNode }) {
  const [displayName, setDisplayName] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const session = authClient.useSession();
  const userId = session.data?.user.id ?? null;

  const load = useCallback(async () => {
    if (userId === null) {
      setDisplayName(null);
      setLoading(false);
      return;
    }
    try {
      setDisplayName((await getProfile()).display_name);
    } catch {
      // 読めなくても、メニューはメールアドレスで出せる。エラーはプロフィール画面で伝える。
      setDisplayName(null);
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    if (session.isPending) {
      return;
    }
    void load();
  }, [load, session.isPending]);

  const value = useMemo(() => ({ displayName, loading, setDisplayName }), [displayName, loading]);
  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
}

export function useProfile(): ProfileState {
  const value = useContext(ProfileContext);
  if (value === null) {
    throw new Error("useProfile は ProfileProvider の中で使う");
  }
  return value;
}
