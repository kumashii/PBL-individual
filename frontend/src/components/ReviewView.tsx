"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { EmptyState } from "@/components/EmptyState";
import { useVocabulary } from "@/components/VocabularyProvider";
import { ApiError, reviewVocabularyItem, type ReviewResult, type VocabularyItem } from "@/lib/api";
import { buildDeck, splitSentence } from "@/lib/review";

type Tally = { known: number; learning: number };

const EMPTY_TALLY: Tally = { known: 0, learning: 0 };

// めくった直後のこの間は、答えを受け付けない。「めくる」のダブルクリックやスペースの 2 度押しで、
// 裏を読む前に「まだ」「覚えた」が記録されてしまうのを防ぐため。その間はボタンも押せない見た目にする
// （押せそうに見えるのに反応しないと、壊れていると感じるため。PR #47 のレビュー）。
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
  // めくってから ANSWER_DELAY_MS たったら true。それまでは「まだ」「覚えた」を受け付けない。
  const [answerReady, setAnswerReady] = useState(false);
  const readyTimerRef = useRef<number | null>(null);

  const flip = useCallback(() => {
    setFlipped(true);
    setAnswerReady(false);
    if (readyTimerRef.current !== null) {
      window.clearTimeout(readyTimerRef.current);
    }
    readyTimerRef.current = window.setTimeout(() => setAnswerReady(true), ANSWER_DELAY_MS);
  }, []);

  // 画面を離れたら、待っている合図を止める（離れたあとに state を書き換えないため）。
  useEffect(() => {
    return () => {
      if (readyTimerRef.current !== null) {
        window.clearTimeout(readyTimerRef.current);
      }
    };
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
      if (card === null || answering || !answerReady) {
        return;
      }
      setAnswering(true);
      setAnswerError(null);
      try {
        await reviewVocabularyItem(card.id, result);
        setTally((current) => ({ ...current, [result]: current[result] + 1 }));
        goNext();
        // 1 枚答えるたびに単語帳の一覧を取り直す。途中で単語帳の画面に移っても「覚えた」の印がそろうようにするため
        // （最後だけ取り直していたら、途中でやめたときに古いままだった。PR #47 のレビュー）。
        // 並べたカードは変えないので、復習の順番には影響しない。
        void refresh();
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
    [answerReady, answering, card, goNext, refresh],
  );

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
      <section className="card review-message">
        <h2>復習</h2>
        <p className="muted">読み込み中です。</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="card review-message">
        <h2>復習</h2>
        <p className="notice notice-error" role="alert">
          {error}
        </p>
      </section>
    );
  }

  if (deck !== null && deck.length === 0) {
    return (
      <section className="review-message review-empty">
        <h2>復習</h2>
        <EmptyState
          icon="review"
          title="復習する単語がまだありません"
          description="単語帳に保存した単語が、ここでカードになります。"
        />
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
        {/* どこまで進んだかを棒でも見せる（issue #48）。答え終えた枚数の割合。 */}
        <div
          className="review-progress"
          role="progressbar"
          aria-label="進み具合"
          aria-valuemin={0}
          aria-valuemax={deck.length}
          aria-valuenow={index}
        >
          <div className="review-progress-bar" style={{ width: `${(index / deck.length) * 100}%` }} />
        </div>
        <span className="muted" aria-live="polite">
          {index + 1} / {deck.length}
        </span>
      </div>
      {index === 0 && allKnown ? (
        <p className="hint">全部「覚えた」になっているので、全部の単語から出しています。</p>
      ) : null}

      {/* めくる前はカードを押してもめくれる（issue #45 の画面案、PR #47 のレビュー）。キーボードでは
          「めくる」のボタンかスペースを使うので、カード自体はボタンにしない（読み上げで同じ操作が 2 つ並ばないように）。 */}
      <div
        className={`card review-card${flipped ? " review-card-flipped" : " review-card-front"}`}
        onClick={flipped ? undefined : flip}
      >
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
              disabled={answering || !answerReady}
            >
              まだ
            </button>
            <button key="known" type="button" className="button-primary" onClick={() => void answer("known")} disabled={answering || !answerReady}>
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
