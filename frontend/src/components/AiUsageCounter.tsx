import type { AiUsage } from "@/lib/api";

// 上限の 8 割以上になったら、回数の色を変えて気づけるようにする（issue #68）。
const AI_USAGE_NEAR_RATIO = 0.8;

export function AiUsageCounter({ usage }: { usage: AiUsage }) {
  const level =
    usage.used >= usage.limit ? " is-full" : usage.used >= usage.limit * AI_USAGE_NEAR_RATIO ? " is-near" : "";
  return (
    <p className={`ai-usage${level}`} title="今日の AI の使用回数 / 1 日の上限">
      <span aria-hidden="true">
        AI {usage.used}/{usage.limit}
      </span>
      <span className="visually-hidden">
        今日の AI 使用: {usage.used} / {usage.limit} 回
      </span>
    </p>
  );
}
