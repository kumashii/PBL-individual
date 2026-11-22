import { AuthForm } from "@/components/AuthForm";
import { redirectIfSignedIn } from "@/lib/auth/server";

export default async function SignInPage({ searchParams }: { searchParams: Promise<{ registered?: string }> }) {
  await redirectIfSignedIn();
  const { registered } = await searchParams;
  return <AuthForm mode="sign-in" registered={registered === "1"} />;
}
