"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { useVocabulary } from "@/components/VocabularyProvider";
import { ApiError, reviewVocabularyItem, type ReviewResult, type VocabularyItem } from "@/lib/api";
import { buildDeck, splitSentence } from "@/lib/review";

type Tally = { known: number; learning: number };

const EMPTY_TALLY: Tally = { known: 0, learning: 0 };

// めくった直後のこの間は、答えを受け付けない。「めくる」のダブルクリックやスペースの 2 度押しで、
// 裏を読む前に「まだ」「覚えた」が記録されてしまうのを防ぐため。
const ANSWER_DELAY_MS = 400;

/**
 * 単語帳の単語をカードで復習する画面（FR-006、issue #45）。
 * 表（単語と出てきたセリフ）→ めくる → 裏（意味と発音）→「覚えた / まだ」で次へ。答えはその場で記録する。
 * 途中で閉じても、答えた分は残る。次に開いたときは「まだ」と、まだ答えていない単語から出す。
 */
export function ReviewView() {
  const { items, loading, error, refresh } = useVocabulary();
  // null は「まだ並べていない」。単語帳を読み終えたら一度だけ並べる。答えるたびに並べ直さないため。
  const [deck, setDeck] = useState<VocabularyItem[] | null>(null);
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [tally, setTally] = useState<Tally>(EMPTY_TALLY);
  const [answering, setAnswering] = useState(false);
  const [answerError, setAnswerError] = useState<string | null>(null);
  const flippedAtRef = useRef(0);

  const flip = useCallback(() => {
    flippedAtRef.current = Date.now();
    setFlipped(true);
  }, []);

  useEffect(() => {
    if (!loading && !error && deck === null) {
      setDeck(buildDeck(items));
    }
  }, [deck, error, items, loading]);

  const card = deck !== null && index < deck.length ? deck[index] : null;
  const finished = deck !== null && deck.length > 0 && index >= deck.length;

  const goNext = useCallback(() => {
    setIndex((current) => current + 1);
    setFlipped(false);
    setAnswerError(null);
  }, []);

  const answer = useCallback(
    async (result: ReviewResult) => {
      if (card === null || answering || Date.now() - flippedAtRef.current < ANSWER_DELAY_MS) {
        return;
      }
      setAnswering(true);
      setAnswerError(null);
      try {
        await reviewVocabularyItem(card.id, result);
        setTally((current) => ({ ...current, [result]: current[result] + 1 }));
        goNext();
      } catch (caught: unknown) {
        if (caught instanceof ApiError && caught.status === 404) {
          // ほかの画面で単語帳から消していた。数えずに次へ進む。
          goNext();
        } else {
          setAnswerError("記録できませんでした。もう一度押してください。");
        }
      } finally {
        setAnswering(false);
      }
    },
    [answering, card, goNext],
  );

  // 最後まで答えたら、単語帳の一覧を取り直す。ヘッダーや単語帳の画面にも「覚えた / まだ」を反映するため。
  useEffect(() => {
    if (finished) {
      void refresh();
    }
  }, [finished, refresh]);

  async function restart() {
    await refresh();
    setDeck(null);
    setIndex(0);
    setFlipped(false);
    setTally(EMPTY_TALLY);
    setAnswerError(null);
  }

  // キーボードでも続けて復習できるようにする。スペース・Enter でめくる、← で「まだ」、→ で「覚えた」。
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (card === null || event.altKey || event.ctrlKey || event.metaKey) {
        return;
      }
      // リンクや入力欄にフォーカスがあるときは、そちらの操作を優先する（Enter でヘッダーのリンクを開けるように）。
      if (event.target instanceof Element && event.target.closest("a, input, textarea, select")) {
        return;
      }
      if (!flipped && (event.key === " " || event.key === "Enter")) {
        event.preventDefault();
        flip();
      } else if (flipped && event.key === "ArrowLeft") {
        event.preventDefault();
        void answer("learning");
      } else if (flipped && event.key === "ArrowRight") {
        event.preventDefault();
        void answer("known");
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [answer, card, flip, flipped]);

  if (loading || (deck === null && !error)) {
    return (
      <section className="card">
        <h2>復習</h2>
        <p className="muted">読み込み中です。</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="card">
        <h2>復習</h2>
        <p className="notice notice-error" role="alert">
          {error}
        </p>
      </section>
    );
  }

  if (deck !== null && deck.length === 0) {
    return (
      <section className="card">
        <h2>復習</h2>
        <p className="muted">
          単語帳に単語を保存すると、ここで復習できます。 <Link href="/">トップで字幕を選ぶ</Link>
        </p>
      </section>
    );
  }

  if (finished && deck !== null) {
    return (
      <section className="card review-done" aria-labelledby="review-done-title">
        <h2 id="review-done-title">おつかれさまでした</h2>
        <p className="review-done-score">
          {deck.length} 枚中 <strong>{tally.known}</strong> 枚を覚えた
        </p>
        <div className="review-actions">
          <button type="button" className="button-primary" onClick={() => void restart()}>
            もう一度
          </button>
          <Link href="/vocabulary" className="button-secondary">
            単語帳を見る
          </Link>
        </div>
      </section>
    );
  }

  if (card === null || deck === null) {
    return null;
  }

  const allKnown = items.length > 0 && items.every((item) => item.review_status === "known");

  return (
    <section className="review" aria-labelledby="review-title">
      <div className="review-status">
        <h2 id="review-title">復習</h2>
        <span className="muted" aria-live="polite">
          {index + 1} / {deck.length}
        </span>
      </div>
      {index === 0 && allKnown ? (
        <p className="hint">全部「覚えた」になっているので、全部の単語から出しています。</p>
      ) : null}

      <div className={`card review-card${flipped ? " review-card-flipped" : ""}`}>
        <p className="review-word">{card.word}</p>
        {card.source_sentence ? (
          <p className="review-sentence">
            {splitSentence(card.source_sentence, card.word).map((part, partIndex) =>
              part.isWord ? <mark key={partIndex}>{part.text}</mark> : <span key={partIndex}>{part.text}</span>,
            )}
          </p>
        ) : null}

        {flipped ? (
          <div className="review-back" aria-live="polite">
            {card.pronunciation ? <p className="muted">{card.pronunciation}</p> : null}
            <p className="vocabulary-definition">{card.definition ?? "（意味は保存されていません）"}</p>
          </div>
        ) : null}
      </div>

      {answerError ? (
        <p className="notice notice-error" role="alert">
          {answerError}
        </p>
      ) : null}

      {/* key を分け、「めくる」と「まだ」を別のボタンとして作る。同じボタンを使い回すと、フォーカスが残り、
          スペースをもう一度押しただけで「まだ」が押されてしまうため。 */}
      <div className="review-actions">
        {flipped ? (
          <>
            <button
              key="learning"
              type="button"
              className="button-secondary"
              onClick={() => void answer("learning")}
              disabled={answering}
            >
              まだ
            </button>
            <button key="known" type="button" className="button-primary" onClick={() => void answer("known")} disabled={answering}>
              覚えた
            </button>
          </>
        ) : (
          <button key="flip" type="button" className="button-primary" onClick={flip}>
            めくる
          </button>
        )}
      </div>
      <p className="muted review-keys">キーボード: スペースでめくる、← まだ、→ 覚えた</p>
    </section>
  );
}
