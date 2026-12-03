import { AuthForm } from "@/components/AuthForm";
import { redirectIfSignedIn } from "@/lib/auth/server";

// ログイン中かを Cookie で確かめるので、前もって作っておけない。明示しないと、ビルドのときに
// Next.js が前もって作ろうとし、Neon Auth がそのときのエラーをログに出す（動きは同じだが、CI のログが紛らわしい）。
export const dynamic = "force-dynamic";

export default async function SignInPage({ searchParams }: { searchParams: Promise<{ registered?: string }> }) {
  await redirectIfSignedIn();
  const { registered } = await searchParams;
  return <AuthForm mode="sign-in" registered={registered === "1"} />;
}
