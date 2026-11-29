/**
 * アプリのマーク（ヘッドホンをしたクマ。issue #62）。画面のヘッダーとメニューに出す。
 * タブとホーム画面のアイコン（`app/icon.svg`）と同じ絵を、ここでは React の部品として書いている。
 * `icon.svg` を `<img>` で読むと、Next.js がアイコン用に付けるアドレスに頼ることになり、読み込みも 1 回増えるため。
 * 2 つがずれないことは `AppMark.test.tsx` で確かめる。
 */
export function AppMark({ size = 32 }: { size?: number }) {
  return (
    <svg className="app-mark" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <circle cx="14" cy="18" r="9" fill="#b97a4a" />
      <circle cx="50" cy="18" r="9" fill="#b97a4a" />
      <circle cx="14" cy="18" r="4.5" fill="#e0b48c" />
      <circle cx="50" cy="18" r="4.5" fill="#e0b48c" />
      <circle cx="32" cy="37" r="23" fill="#b97a4a" />
      <path d="M8 38a24 24 0 0 1 48 0" fill="none" stroke="#58cc02" strokeWidth="5" strokeLinecap="round" />
      <rect x="2.5" y="31" width="10" height="17" rx="5" fill="#58cc02" />
      <rect x="51.5" y="31" width="10" height="17" rx="5" fill="#58cc02" />
      <ellipse cx="32" cy="45" rx="10" ry="7.5" fill="#f1d6b8" />
      <ellipse cx="32" cy="42" rx="3.4" ry="2.5" fill="#3c3c3c" />
      <circle cx="24" cy="34" r="3.5" fill="#3c3c3c" />
      <circle cx="40" cy="34" r="3.5" fill="#3c3c3c" />
      <path d="M29.5 47q2.5 2.5 5 0" fill="none" stroke="#3c3c3c" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}
