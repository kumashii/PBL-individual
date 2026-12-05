import { useEffect, useState, type RefObject } from "react";

import { ApiError, type SubtitleCue } from "@/lib/api";

// 字幕の行ごとに AI で作るもの（カタカナの読み issue #49、日本語訳 issue #52）を、画面で頼む仕組み。
// 頼み方は同じなので、ここにまとめる。

// 1 回で頼む行数。バックエンドの上限（MAX_BATCH）と同じ。オーナーと決めた（issue #49）。
export const AI_BATCH_SIZE = 20;
// Groq の 1 分の上限に当たったときに待つ時間。1 分の上限（8,000 トークン）は 20 行で 1 分に 2〜4 回ほど（2026-11-23 の試し）。
const RATE_LIMIT_WAIT_MS = 15_000;

/**
 * 頼む順番に行を並べる。今の行（無ければ先頭）から後ろへ、そのあと前の行。
 * 見ている行の分が先にそろうようにするため（長い動画は全部そろうまで 1〜2 分かかる）。
 */
export function orderFrom<T>(items: T[], startIndex: number | null): T[] {
  const start = startIndex === null ? 0 : Math.min(Math.max(startIndex, 0), items.length);
  return [...items.slice(start), ...items.slice(0, start)];
}

/**
 * ブラウザに覚えさせるオン・オフ。最初はオフ。
 * 覚えた値は、画面を出したあとに読む（サーバーで作る最初の画面と食い違わないようにするため）。
 */
export function useStoredSwitch(storageKey: string): [boolean, () => void] {
  const [on, setOn] = useState(false);

  useEffect(() => {
    try {
      setOn(window.localStorage.getItem(storageKey) === "1");
    } catch {
      // 読めないときはオフのまま。
    }
  }, [storageKey]);

  function toggle() {
    const next = !on;
    setOn(next);
    try {
      window.localStorage.setItem(storageKey, next ? "1" : "0");
    } catch {
      // 覚えられなくても、今の画面での切り替えはできる。
    }
  }

  return [on, toggle];
}

type AiLinesOptions<T> = {
  /** オンのときだけ頼む。オフにしたら途中で止める。 */
  enabled: boolean;
  sourceId: string;
  /** 字幕の行。読み込む前は null。 */
  cues: SubtitleCue[] | null;
  /** 頼む順番を決めるときの今の行。今の行が変わるたびに頼む流れをやり直さないよう、ref で受け取る。 */
  currentIndexRef: RefObject<number | null>;
  /** 保存済みの分を返す（AI は呼ばない）。毎回同じ関数を渡す。 */
  list: (sourceId: string) => Promise<T[]>;
  /** 指定した行の分を作って返す（20 行まで）。毎回同じ関数を渡す。 */
  generate: (sourceId: string, cueIds: string[]) => Promise<T[]>;
  /** 失敗を利用者向けの文にする。毎回同じ関数を渡す。 */
  describeError: (error: unknown) => string;
  /** AI を使ったあとに呼ぶ（今日の使用回数を読み直す）。毎回同じ関数を渡す。 */
  onUsed: () => void;
};

/**
 * オンのとき、保存済みの分を読み、まだ無い行を今の行から 20 行ずつ頼む。
 * 1 分の上限に当たったら waiting を true にして少し待って頼み直し、それ以外の失敗では止めて notice に理由を出す。
 * 待ちはエラーではないので、notice（赤い枠）には入れない（issue #68）。
 */
export function useAiLines<T extends { cue_id: string }>({
  enabled,
  sourceId,
  cues,
  currentIndexRef,
  list,
  generate,
  describeError,
  onUsed,
}: AiLinesOptions<T>) {
  const [items, setItems] = useState<Map<string, T>>(() => new Map());
  const [pendingIds, setPendingIds] = useState<Set<string>>(() => new Set());
  const [notice, setNotice] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(false);

  useEffect(() => {
    if (!enabled || cues === null) {
      return;
    }
    let cancelled = false;
    const allCues = cues;
    async function run() {
      setNotice(null);
      let saved: Map<string, T>;
      try {
        const rows = await list(sourceId);
        saved = new Map(rows.map((row) => [row.cue_id, row]));
      } catch (error: unknown) {
        if (!cancelled) {
          setNotice(describeError(error));
        }
        return;
      }
      if (cancelled) {
        return;
      }
      setItems(saved);
      onUsed();
      const missing = orderFrom(allCues, currentIndexRef.current).filter((cue) => !saved.has(cue.id));
      let index = 0;
      while (index < missing.length && !cancelled) {
        const batch = missing.slice(index, index + AI_BATCH_SIZE);
        setPendingIds(new Set(batch.map((cue) => cue.id)));
        try {
          const rows = await generate(
            sourceId,
            batch.map((cue) => cue.id),
          );
          if (cancelled) {
            return;
          }
          setItems((current) => {
            const next = new Map(current);
            for (const row of rows) {
              next.set(row.cue_id, row);
            }
            return next;
          });
          index += AI_BATCH_SIZE;
          onUsed();
        } catch (error: unknown) {
          if (cancelled) {
            return;
          }
          if (error instanceof ApiError && error.code === "AI_RATE_LIMITED") {
            // 1 分の上限。少し待って同じ行を頼み直す。
            setWaiting(true);
            await new Promise((resolve) => window.setTimeout(resolve, RATE_LIMIT_WAIT_MS));
            if (!cancelled) {
              setWaiting(false);
            }
            continue;
          }
          setNotice(describeError(error));
          break;
        }
      }
      if (!cancelled) {
        setPendingIds(new Set());
      }
    }
    void run();
    return () => {
      cancelled = true;
      setPendingIds(new Set());
      setWaiting(false);
    };
  }, [enabled, cues, sourceId, currentIndexRef, list, generate, describeError, onUsed]);

  return { items, pendingIds, notice, waiting };
}

/**
 * AI が混み合って待っているとき、「待っています」を出す行を 1 つ選ぶ（issue #68）。
 * 頼んでいる行のうち最初の行（今の行にいちばん近い）にする。読みと訳の両方が待っていたら、読みの方を使う。
 */
export function waitingCueId(...pendingSets: (Set<string> | null)[]): string | null {
  for (const pending of pendingSets) {
    const first = pending?.values().next().value;
    if (first !== undefined) {
      return first;
    }
  }
  return null;
}
