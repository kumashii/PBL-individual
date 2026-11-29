"use client";

import Link from "next/link";
import { useState } from "react";

import { EmptyState } from "@/components/EmptyState";
import { useVocabulary } from "@/components/VocabularyProvider";
import { ApiError, deleteVocabularyItem, type VocabularyItem } from "@/lib/api";

const dateFormat = new Intl.DateTimeFormat("ja-JP", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function VocabularyList() {
  const { items, loading, error, refresh } = useVocabulary();
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  // 「まだ」には、一度も答えていない単語も含める（復習画面で次に出す単語と同じ数え方）。
  const knownCount = items.filter((item) => item.review_status === "known").length;

  async function onDelete(item: VocabularyItem) {
    // 消した単語は戻せないので、押し間違いに備えて一度だけ確かめる。
    if (!window.confirm(`「${item.word}」を単語帳から削除しますか？`)) {
      return;
    }
    setDeletingId(item.id);
    setDeleteError(null);
    try {
      await deleteVocabularyItem(item.id);
    } catch (caught: unknown) {
      // ほかの画面ですでに消していた（404）なら、一覧を取り直せば消える。エラーとしては出さない。
      if (!(caught instanceof ApiError && caught.status === 404)) {
        setDeleteError("削除できませんでした。しばらくしてから、もう一度試してください。");
      }
    } finally {
      await refresh();
      setDeletingId(null);
    }
  }

  return (
    <section className="vocabulary" aria-labelledby="vocabulary-title">
      <div className="vocabulary-summary">
        <h2 id="vocabulary-title">単語帳{loading ? "" : `（${items.length}語）`}</h2>
        {!loading && !error && items.length > 0 ? (
          <span className="muted">
            覚えた {knownCount} 語 ・ まだ {items.length - knownCount} 語
          </span>
        ) : null}
      </div>
      {loading ? <p className="muted">読み込み中です。</p> : null}
      {error ? (
        <p className="notice notice-error" role="alert">
          {error}
        </p>
      ) : null}
      {deleteError ? (
        <p className="notice notice-error" role="alert">
          {deleteError}
        </p>
      ) : null}
      {!loading && !error && items.length === 0 ? (
        <EmptyState
          icon="vocabulary"
          title="単語帳はまだ空です"
          description="字幕の中の単語を保存すると、ここに並びます。"
        />
      ) : null}
      <ul className="vocabulary-list">
        {items.map((item) => (
          <li key={item.id} className="card vocabulary-item">
            <div className="vocabulary-head">
              <span className="vocabulary-word">{item.word}</span>
              {/* 復習で「覚えた」にした単語だけに印を付ける（issue #45 でオーナーが決めた）。
                  「まだ」や未回答には付けない。印が多いと、どれを覚えたかが目に入りにくくなるため。 */}
              {item.review_status === "known" ? <span className="badge-known">覚えた</span> : null}
              {item.pronunciation ? <span className="muted">{item.pronunciation}</span> : null}
              <time className="muted vocabulary-date" dateTime={item.created_at}>
                {dateFormat.format(new Date(item.created_at))}
              </time>
            </div>
            <p className="vocabulary-definition">{item.definition ?? "（意味は保存されていません）"}</p>
            {item.source_sentence ? (
              <p className="vocabulary-sentence">
                <span className="muted">出てきたセリフ: </span>
                {item.source_sentence}
              </p>
            ) : null}
            <div className="vocabulary-actions">
              {item.source_id ? (
                <Link className="button-secondary" href={studyHref(item)}>
                  開く
                </Link>
              ) : (
                <span className="muted">出典の字幕は削除されています</span>
              )}
              <button
                type="button"
                className="button-danger"
                onClick={() => void onDelete(item)}
                disabled={deletingId !== null}
                aria-label={`「${item.word}」を削除`}
              >
                {deletingId === item.id ? "削除中…" : "削除"}
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function studyHref(item: VocabularyItem): string {
  const base = `/study/${item.source_id}`;
  return item.cue_id ? `${base}?cue=${encodeURIComponent(item.cue_id)}` : base;
}
