import { useState, type FormEvent } from "react";
import { ApiError, CONNECTION_ERROR_MESSAGE, isConnectionError } from "../api";
import { vendorApi, type Vendor } from "./api";

type Errors = { login?: string; password?: string; form?: string };

export default function SignInForm({ onSignedIn }: { onSignedIn: (vendor: Vendor) => void }) {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found: Errors = {};
    if (!login.trim()) found.login = "請輸入帳號";
    if (!password) found.password = "請輸入密碼";
    setErrors(found);
    if (found.login || found.password) return;

    setLoading(true);
    try {
      onSignedIn(await vendorApi.signIn(login.trim(), password));
    } catch (error) {
      setErrors({ form: signInMessage(error) });
      setPassword("");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="mx-auto flex w-full max-w-sm flex-col gap-4">
      <h1 className="text-2xl font-bold">攤商登入</h1>
      <Field
        label="帳號"
        value={login}
        onChange={setLogin}
        error={errors.login}
        autoComplete="username"
      />
      <Field
        label="密碼"
        type="password"
        value={password}
        onChange={setPassword}
        error={errors.password}
        autoComplete="current-password"
      />
      {errors.form && (
        <p role="alert" className="rounded-lg bg-red-950 px-4 py-3 text-red-200">
          {errors.form}
        </p>
      )}
      <button
        type="submit"
        disabled={loading}
        className="min-h-14 rounded-xl bg-amber-400 text-lg font-bold text-neutral-950 active:bg-amber-300 disabled:opacity-60"
      >
        {loading ? "登入中…" : "登入"}
      </button>
    </form>
  );
}

type SignInErrorCode = "invalid_credentials" | "too_many_sign_ins";

/** A Chinese message for every error code a sign-in can get.
 * The API's English `message` is never shown. */
const SIGN_IN_FAILURE: Record<SignInErrorCode, string> = {
  invalid_credentials: "帳號或密碼錯誤",
  too_many_sign_ins: "嘗試太多次了，請 10 分鐘後再試，或聯絡主辦單位。",
};

function signInMessage(error: unknown): string {
  if (isConnectionError(error)) return CONNECTION_ERROR_MESSAGE;
  if (error instanceof ApiError && Object.hasOwn(SIGN_IN_FAILURE, error.code))
    return SIGN_IN_FAILURE[error.code as SignInErrorCode];
  return "登入失敗，請再試一次";
}

function Field(props: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  type?: string;
  autoComplete: string;
}) {
  const id = `field-${props.autoComplete}`;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-neutral-300">
        {props.label}
      </label>
      <input
        id={id}
        type={props.type ?? "text"}
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
        autoComplete={props.autoComplete}
        autoCapitalize="none"
        aria-invalid={props.error ? true : undefined}
        aria-describedby={props.error ? `${id}-error` : undefined}
        className={`min-h-12 rounded-xl border bg-neutral-900 px-4 text-lg outline-none focus:border-amber-400 ${
          props.error ? "border-red-500" : "border-neutral-700"
        }`}
      />
      {props.error && (
        <p id={`${id}-error`} className="text-sm text-red-400">
          {props.error}
        </p>
      )}
    </div>
  );
}
