/** 表示名の決まり（issue #76）。バックエンド（app/services/profile.py）と同じにする。 */
export const DISPLAY_NAME_MAX_LENGTH = 20;

/** 文字数。絵文字などを 2 文字と数えないよう、コードポイントで数える（Python の len と同じ）。 */
export function countChars(value: string): number {
  return Array.from(value).length;
}

/**
 * 送る前に表示名を確かめる。だめなら理由（画面に出す日本語）、よければ null。
 * 文言はバックエンドの理由と同じにする。送らずに止めても、送って断られても、同じ言葉が出るようにするため。
 */
export function displayNameError(value: string): string | null {
  const name = value.trim();
  if (name === "") {
    return "名前を入力してください。";
  }
  // eslint-disable-next-line no-control-regex
  if (/[\u0000-\u001f\u007f-\u009f]/.test(name)) {
    return "名前に使えない文字が含まれています。";
  }
  if (countChars(name) > DISPLAY_NAME_MAX_LENGTH) {
    return `名前は ${DISPLAY_NAME_MAX_LENGTH} 文字以内にしてください。`;
  }
  return null;
}

/** メニューとプロフィールの丸に出す 1 文字。名前の最初の文字（英字は大文字）。 */
export function initialOf(name: string): string {
  const first = Array.from(name.trim())[0] ?? "";
  return first.toUpperCase();
}

/** "2026-12-07" を "12/7" にする。グラフの横軸に使う。 */
export function shortDate(isoDate: string): string {
  const [, month, day] = isoDate.split("-");
  return `${Number(month)}/${Number(day)}`;
}
