"use client";

import { FormEvent, useEffect, useState } from "react";

import { createSource, listSources, type Source } from "@/lib/api";

export function ProvisionalSourceForm() {
  const [title, setTitle] = useState("");
  const [items, setItems] = useState<Source[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    listSources()
      .then((sources) => {
        if (active) {
          setItems(sources);
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setError(reason instanceof Error ? reason.message : "一覧を取得できませんでした。");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await createSource(title);
      setTitle("");
      setItems(await listSources());
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "保存できませんでした。");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section>
      <h2>ソース</h2>
      <p>表示名を保存すると、一覧に追加されます。</p>
      <form className="source-form" onSubmit={onSubmit}>
        <label htmlFor="source-title">表示名</label>
        <div className="source-form-row">
          <input
            id="source-title"
            name="title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={500}
            autoComplete="off"
            required
          />
          <button type="submit" disabled={submitting}>
            保存
          </button>
        </div>
      </form>
      {error ? (
        <p className="error" role="alert">
          {error}
        </p>
      ) : null}
      {loading ? <p>読み込み中です。</p> : null}
      {!loading && !error && items.length === 0 ? <p>まだありません。</p> : null}
      <ul className="source-list">
        {items.map((item) => (
          <li key={item.id}>{item.title ?? "（無題）"}</li>
        ))}
      </ul>
    </section>
  );
}
