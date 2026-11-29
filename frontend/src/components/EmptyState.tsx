import Link from "next/link";

type Props = {
  /** 目印の絵。単語帳は本、復習はカード。 */
  icon: "vocabulary" | "review";
  title: string;
  description: string;
};

/**
 * 単語帳と復習が空のときに出す案内（issue #59）。
 * 次にやることを 1・2・3 の手順で見せ、トップへ進むボタンを置く。
 * 単語を集める手順はどちらも同じなので、部品を 1 つにして、見出しと説明だけを変える。
 */
export function EmptyState({ icon, title, description }: Props) {
  return (
    <div className="card empty-state">
      <div className="empty-state-mark" aria-hidden="true">
        {icon === "vocabulary" ? <BookIcon /> : <CardsIcon />}
      </div>
      <h3>{title}</h3>
      <p className="empty-state-description">{description}</p>
      <ol className="empty-state-steps">
        <li>
          字幕を選ぶ<span>トップで取り込む</span>
        </li>
        <li>
          単語を押す<span>学習画面の字幕で</span>
        </li>
        <li>
          保存する<span>「単語帳に保存」</span>
        </li>
      </ol>
      <Link className="button-primary" href="/">
        トップで字幕を選ぶ
      </Link>
    </div>
  );
}

function BookIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2z" />
      <path d="M4 19V5" />
      <path d="M9 8h6" />
    </svg>
  );
}

function CardsIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="6" width="14" height="14" rx="2" />
      <path d="M7 3h12a2 2 0 0 1 2 2v12" />
    </svg>
  );
}
