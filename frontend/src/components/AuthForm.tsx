"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { isAuthApiError } from "@neon/auth/next";

import { authClient } from "@/lib/auth/client";

type Mode = "sign-in" | "sign-up";

const PASSWORD_MIN_LENGTH = 8;

// Neon Auth（Better Auth）のエラーコードを、利用者向けの日本語にする。知らないコードは汎用の文にする。
// SDK は失敗を例外（AuthApiError）で返す。そのとき元のコードは error.error.code に残る（error.code は SDK がまとめた別の名前）。
const ERROR_MESSAGES: Record<string, string> = {
  INVALID_EMAIL_OR_PASSWORD: "メールアドレスかパスワードが違います。",
  INVALID_EMAIL: "メールアドレスの形を確かめてください。",
  INVALID_PASSWORD: "メールアドレスかパスワードが違います。",
  USER_ALREADY_EXISTS: "このメールアドレスはもう登録されています。ログインしてください。",
  USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL: "このメールアドレスはもう登録されています。ログインしてください。",
  PASSWORD_TOO_SHORT: `パスワードは ${PASSWORD_MIN_LENGTH} 文字以上にしてください。`,
  PASSWORD_TOO_LONG: "パスワードが長すぎます。",
  EMAIL_NOT_VERIFIED: "メールアドレスの確認が済んでいません。",
};

export function AuthForm({ mode }: { mode: Mode }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isSignUp = mode === "sign-up";

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }
    if (isSignUp && password.length < PASSWORD_MIN_LENGTH) {
      setError(`パスワードは ${PASSWORD_MIN_LENGTH} 文字以上にしてください。`);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const result = isSignUp
        ? // Neon Auth は登録に名前が要る。入力の手間を増やさないよう、メールアドレスの @ より前を使う。
          await authClient.signUp.email({ email, password, name: email.split("@")[0] || email })
        : await authClient.signIn.email({ email, password });
      if (result.error) {
        setError(ERROR_MESSAGES[result.error.code ?? ""] ?? describeStatus(result.error.status));
        return;
      }
      // 画面を読み込み直し、ログインの Cookie を付けたうえでトップを開く（単語帳などもその人の分を取り直す）。
      window.location.assign("/");
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="main auth-main">
      <section className="card auth-card" aria-labelledby="auth-title">
        <h2 id="auth-title">{isSignUp ? "新しく登録する" : "ログイン"}</h2>
        <form className="auth-form" onSubmit={onSubmit} noValidate>
          <label className="field">
            <span className="field-label">メールアドレス</span>
            <input
              type="email"
              name="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          <label className="field">
            <span className="field-label">パスワード{isSignUp ? `（${PASSWORD_MIN_LENGTH} 文字以上）` : ""}</span>
            <input
              type="password"
              name="password"
              autoComplete={isSignUp ? "new-password" : "current-password"}
              required
              minLength={isSignUp ? PASSWORD_MIN_LENGTH : undefined}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          {error ? (
            <p className="notice notice-error" role="alert">
              {error}
            </p>
          ) : null}
          <button type="submit" className="button-primary" disabled={submitting || !email || !password}>
            {submitting ? "送っています…" : isSignUp ? "登録する" : "ログインする"}
          </button>
        </form>
        <p className="auth-switch">
          {isSignUp ? (
            <>
              登録済みの方は <Link href="/auth/sign-in">ログイン</Link>
            </>
          ) : (
            <>
              はじめての方は <Link href="/auth/sign-up">新しく登録する</Link>
            </>
          )}
        </p>
      </section>
    </main>
  );
}

function describeError(caught: unknown): string {
  if (isAuthApiError(caught)) {
    const original = (caught as { error?: { code?: unknown } }).error?.code;
    return (typeof original === "string" && ERROR_MESSAGES[original]) || describeStatus(caught.status);
  }
  // 応答が無い（画面のサーバーや Neon Auth に届かない）。
  return "ログインのサービスにつながりませんでした。時間をおいて、もう一度試してください。";
}

function describeStatus(status: number | undefined): string {
  if (status === 429) {
    return "試す回数が多すぎます。少し待ってから、もう一度試してください。";
  }
  return "うまくいきませんでした。入力を確かめて、もう一度試してください。";
}
