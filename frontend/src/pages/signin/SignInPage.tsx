import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { login } from "../../features/auth/api";
import AuthField from "../../features/auth/components/AuthField";
import AuthForm from "../../features/auth/components/AuthForm";
import AuthLayout from "../../features/auth/components/AuthLayout";
import { useAuth } from "../../features/auth/useAuth";
import { useAuthStage } from "../../features/auth/useAuthStage";
import { saveToken } from "../../lib/token";

// Long enough to read the terminal's success line before leaving.
const SUCCESS_PAUSE_MS = 600;

export default function SignInPage() {
  const navigate = useNavigate();
  const { refreshUser } = useAuth();
  const { report } = useAuthStage();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    report("pending", "checking your account…");
    try {
      const { access_token } = await login(email, password);
      saveToken(access_token);
      await refreshUser();
      report("success", "you're in");
      await new Promise((resolve) => setTimeout(resolve, SUCCESS_PAUSE_MS));
      navigate("/", { state: { fromSignIn: true } });
    } catch (err) {
      report("error", "that didn't work, check the form");
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="Sign in"
      footer={
        <>
          Don&apos;t have an account? <Link to="/signup">Create one</Link>
        </>
      }
    >
      <AuthForm
        onSubmit={handleSubmit}
        error={error}
        loading={loading}
        submitLabel="Sign in"
        loadingLabel="Signing in…"
      >
        <AuthField
          id="email"
          label="Email"
          type="email"
          placeholder="name@example.com"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <AuthField
          id="password"
          label="Password"
          type="password"
          placeholder="Your password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
      </AuthForm>
    </AuthLayout>
  );
}
