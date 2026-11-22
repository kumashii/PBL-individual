import { AuthForm } from "@/components/AuthForm";
import { redirectIfSignedIn } from "@/lib/auth/server";

export default async function SignUpPage() {
  await redirectIfSignedIn();
  return <AuthForm mode="sign-up" />;
}
