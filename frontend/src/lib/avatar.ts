/** プロフィールのアイコンで選べる動物と小物（issue #80）。名前はバックエンド（app/services/profile.py）と同じにする。 */

export const AVATAR_ANIMALS = [
  { key: "bear", label: "クマ" },
  { key: "cat", label: "ネコ" },
  { key: "dog", label: "イヌ" },
  { key: "rabbit", label: "ウサギ" },
  { key: "panda", label: "パンダ" },
  { key: "penguin", label: "ペンギン" },
  { key: "fox", label: "キツネ" },
  { key: "owl", label: "フクロウ" },
  { key: "frog", label: "カエル" },
  { key: "koala", label: "コアラ" },
  { key: "chick", label: "ヒヨコ" },
  { key: "hamster", label: "ハムスター" },
] as const;

export const ACCESSORY_LABELS: Record<string, string> = {
  ribbon: "リボン",
  glasses: "メガネ",
  headphones: "ヘッドホン",
  beret: "ベレー帽",
  scarf: "マフラー",
  crown: "王冠",
};

export function animalLabel(key: string): string {
  return AVATAR_ANIMALS.find((animal) => animal.key === key)?.label ?? key;
}

export function accessoryLabel(key: string | null): string {
  return key === null ? "なし" : (ACCESSORY_LABELS[key] ?? key);
}

/** まだ使えない小物に添える条件の短い文（例:「覚えた 50 語」）。 */
export function requirementText(kind: "vocabulary" | "known" | null, count: number): string {
  if (kind === null) {
    return "";
  }
  return `${kind === "vocabulary" ? "単語帳" : "覚えた"} ${count} 語`;
}
