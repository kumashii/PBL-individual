"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { getProfile, type Avatar } from "@/lib/api";
import { authClient } from "@/lib/auth/client";

type ProfileState = {
  /** 本人が決めた表示名。まだ決めていなければ null。 */
  displayName: string | null;
  /** プロフィールのアイコン（issue #80）。 */
  avatar: Avatar;
  loading: boolean;
  /** プロフィール画面で保存したあとに呼び、メニューの名前をすぐに変える。 */
  setDisplayName: (name: string | null) => void;
  /** プロフィール画面でアイコンを保存したあとに呼び、メニューの丸をすぐに変える。 */
  setAvatar: (avatar: Avatar) => void;
};

const NO_AVATAR: Avatar = { animal: null, accessory: null };

const ProfileContext = createContext<ProfileState | null>(null);

/**
 * 表示名とアイコンを、画面をまたいで 1 か所で持つ（issue #76、#80）。
 * メニューの一番下に名前とアイコンを出すので、プロフィール画面で保存したら、移らなくてもメニューが変わるようにする。
 */
export function ProfileProvider({ children }: { children: ReactNode }) {
  const [displayName, setDisplayName] = useState<string | null>(null);
  const [avatar, setAvatar] = useState<Avatar>(NO_AVATAR);
  const [loading, setLoading] = useState(true);
  const session = authClient.useSession();
  const userId = session.data?.user.id ?? null;

  const load = useCallback(async () => {
    if (userId === null) {
      setDisplayName(null);
      setAvatar(NO_AVATAR);
      setLoading(false);
      return;
    }
    try {
      const profile = await getProfile();
      setDisplayName(profile.display_name);
      setAvatar(profile.avatar);
    } catch {
      // 読めなくても、メニューはメールアドレスで出せる。エラーはプロフィール画面で伝える。
      setDisplayName(null);
      setAvatar(NO_AVATAR);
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

  const value = useMemo(
    () => ({ displayName, avatar, loading, setDisplayName, setAvatar }),
    [displayName, avatar, loading],
  );
  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
}

export function useProfile(): ProfileState {
  const value = useContext(ProfileContext);
  if (value === null) {
    throw new Error("useProfile は ProfileProvider の中で使う");
  }
  return value;
}
