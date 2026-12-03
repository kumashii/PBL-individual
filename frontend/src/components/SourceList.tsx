import Link from "next/link";

import type { Source } from "@/lib/api";

type Props = {
  items: Source[];
  loading: boolean;
  error: string | null;
  highlightId: string | null;
};

const dateFormat = new Intl.DateTimeFormat("ja-JP", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function SourceList({ items, loading, error, highlightId }: Props) {
  return (
    <section className="card" aria-labelledby="source-list-title">
      <h2 id="source-list-title">取り込んだ字幕</h2>
      {loading ? <p className="muted">読み込み中です。</p> : null}
      {error ? (
        <p className="error" role="alert">
          {error}
        </p>
      ) : null}
      {!loading && !error && items.length === 0 ? (
        <p className="muted">まだありません。上から YouTube の URL かファイルを取り込んでください。</p>
      ) : null}
      <ul className="source-list">
        {items.map((item) => (
          <li key={item.id} className={item.id === highlightId ? "is-new" : undefined}>
            <span className={`badge badge-${item.source_type}`}>
              {item.source_type === "youtube" ? "YouTube" : "ファイル"}
            </span>
            <Link className="source-title" href={`/study/${item.id}`}>
              {item.title ?? "（無題）"}
            </Link>
            <time className="muted" dateTime={item.created_at}>
              {dateFormat.format(new Date(item.created_at))}
            </time>
          </li>
        ))}
      </ul>
    </section>
  );
}
