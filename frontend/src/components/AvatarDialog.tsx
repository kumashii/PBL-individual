"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";

import { Avatar } from "@/components/Avatar";
import { useProfile } from "@/components/ProfileProvider";
import { ApiError, updateAvatar, type Profile } from "@/lib/api";
import { AVATAR_ANIMALS, accessoryLabel, animalLabel, requirementText } from "@/lib/avatar";

type Tab = "animals" | "accessories";

/**
 * アイコンを選ぶ小さな窓（issue #80）。動物と小物をタブで切り替え、上の見本で組み合わせを見せる。
 * 「これにする」で保存し、「やめる」「×」・Esc では何も変えない。
 * アイコン選びはプロフィールの主役ではないので、画面に欄を広げず、窓で開く形にした（オーナーがモックで選んだ）。
 */
export function AvatarDialog({
  profile,
  onClose,
  onSaved,
}: {
  profile: Profile;
  onClose: () => void;
  onSaved: (profile: Profile) => void;
}) {
  const { setAvatar } = useProfile();
  const [animal, setAnimal] = useState<string | null>(profile.avatar.animal);
  const [accessory, setAccessory] = useState<string | null>(profile.avatar.accessory);
  const [tab, setTab] = useState<Tab>("animals");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const titleId = useId();
  const panelId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);

  // 開いたら窓の中に移り、閉じたら開いたボタンに戻す。キーボードで使う人が迷わないように。
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    dialogRef.current?.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    return () => opener?.focus();
  }, []);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape" && !saving) {
      event.stopPropagation();
      onClose();
      return;
    }
    if (event.key === "Tab") {
      keepFocusInside(event);
    }
  }

  // Tab で窓の外（後ろの画面）へ移らないよう、最後の次は最初に、最初の前は最後に戻す。
  function keepFocusInside(event: KeyboardEvent<HTMLDivElement>) {
    const focusable = Array.from(
      dialogRef.current?.querySelectorAll<HTMLElement>("button:not(:disabled), [href], input, [tabindex]:not([tabindex='-1'])") ?? [],
    );
    if (focusable.length === 0) {
      return;
    }
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    const active = document.activeElement;
    const inside = active instanceof HTMLElement && dialogRef.current?.contains(active);
    if (event.shiftKey && (active === first || !inside)) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && (active === last || !inside)) {
      event.preventDefault();
      first.focus();
    }
  }

  async function confirm() {
    setSaving(true);
    setError(null);
    try {
      const next = await updateAvatar({ animal, accessory });
      setAvatar(next.avatar);
      onSaved(next);
    } catch (err) {
      setError(
        err instanceof ApiError && err.code === "INVALID_REQUEST" && err.message
          ? err.message
          : "保存できませんでした。時間をおいてもう一度試してください。",
      );
      setSaving(false);
    }
  }

  // 動物を選ばないときは、名前があれば頭文字、無ければ人の形になる。名前が無いのに「頭文字」と書くと食い違うので、呼び方を変える。
  const noneLabel = profile.display_name ? "頭文字" : "なし";
  const animalName = animal === null ? noneLabel : animalLabel(animal);
  const summary = accessory ? `${animalName}・${accessoryLabel(accessory)} にする` : `${animalName} にする`;
  const animalOptions: { key: string | null; label: string }[] = [{ key: null, label: noneLabel }, ...AVATAR_ANIMALS];

  return (
    <div className="avatar-dialog-backdrop" onClick={saving ? undefined : onClose}>
      <div
        ref={dialogRef}
        className="avatar-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
        onKeyDown={onKeyDown}
      >
        <div className="avatar-dialog-head">
          <h3 id={titleId}>アイコンを選ぶ</h3>
          <button type="button" className="avatar-dialog-close" onClick={onClose} disabled={saving} aria-label="閉じる">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true" focusable="false">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </div>

        <div className="avatar-dialog-preview">
          <Avatar animal={animal} accessory={accessory} name={profile.display_name} size={72} />
          <span>{summary}</span>
        </div>

        <div className="avatar-tabs" role="tablist" aria-label="選ぶもの">
          <TabButton current={tab} value="animals" controls={panelId} onSelect={setTab} autoFocus>
            動物
          </TabButton>
          <TabButton current={tab} value="accessories" controls={panelId} onSelect={setTab}>
            小物
          </TabButton>
        </div>

        <div id={panelId} role="tabpanel" className="avatar-panel">
          {tab === "animals" ? (
            <div className="avatar-grid">
              {animalOptions.map((option) => (
                <button
                  key={option.key ?? "initial"}
                  type="button"
                  className="avatar-option"
                  aria-pressed={animal === option.key}
                  onClick={() => setAnimal(option.key)}
                >
                  <Avatar animal={option.key} name={profile.display_name} size={52} />
                  <span>{option.label}</span>
                </button>
              ))}
            </div>
          ) : (
            <div className="avatar-grid is-accessories">
              <button type="button" className="avatar-option" aria-pressed={accessory === null} onClick={() => setAccessory(null)}>
                <Avatar animal={animal} name={profile.display_name} size={56} />
                <span>なし</span>
              </button>
              {profile.accessories.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  className="avatar-option"
                  aria-pressed={accessory === item.key}
                  disabled={!item.unlocked}
                  onClick={() => setAccessory(item.key)}
                >
                  <Avatar animal={animal} accessory={item.key} name={profile.display_name} size={56} />
                  <span>{accessoryLabel(item.key)}</span>
                  {item.unlocked ? null : (
                    <span className="avatar-lock">
                      <LockIcon />
                      {requirementText(item.requirement_kind, item.requirement_count)}
                    </span>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        {error ? (
          <p className="notice notice-error" role="alert">
            {error}
          </p>
        ) : null}

        <div className="avatar-dialog-actions">
          <button type="button" className="button-secondary" onClick={onClose} disabled={saving}>
            やめる
          </button>
          <button type="button" className="button-primary" onClick={confirm} disabled={saving}>
            {saving ? "保存中…" : "これにする"}
          </button>
        </div>
      </div>
    </div>
  );
}

function TabButton({
  current,
  value,
  controls,
  onSelect,
  autoFocus = false,
  children,
}: {
  current: Tab;
  value: Tab;
  controls: string;
  onSelect: (tab: Tab) => void;
  autoFocus?: boolean;
  children: string;
}) {
  return (
    <button
      type="button"
      role="tab"
      className="avatar-tab"
      aria-selected={current === value}
      aria-controls={controls}
      onClick={() => onSelect(value)}
      data-autofocus={autoFocus ? "" : undefined}
    >
      {children}
    </button>
  );
}

function LockIcon() {
  return (
    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true" focusable="false">
      <rect x="5" y="11" width="14" height="10" rx="2" />
      <path d="M8 11V8a4 4 0 0 1 8 0v3" />
    </svg>
  );
}
