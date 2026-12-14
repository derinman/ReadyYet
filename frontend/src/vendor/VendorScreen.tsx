import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api";
import { vendorApi, type Vendor } from "./api";
import Logo from "../Logo";
import SignInForm from "./SignInForm";
import TicketPanel from "./TicketPanel";

type State =
  | { kind: "checking" }
  | { kind: "signed-out" }
  | { kind: "offline" }
  | { kind: "signed-in"; vendor: Vendor };

/** The Vendor screen at /vendor: sign-in, then issuing Tickets and the live list. */
export default function VendorScreen() {
  const [state, setState] = useState<State>({ kind: "checking" });
  const [signingOut, setSigningOut] = useState(false);
  const signedOut = useCallback(() => setState({ kind: "signed-out" }), []);

  async function check() {
    setState({ kind: "checking" });
    try {
      setState({ kind: "signed-in", vendor: await vendorApi.me() });
    } catch (error) {
      setState(error instanceof ApiError && error.status === 401 ? { kind: "signed-out" } : { kind: "offline" });
    }
  }

  useEffect(() => {
    void check();
  }, []);

  async function signOut() {
    setSigningOut(true);
    try {
      await vendorApi.signOut();
      setState({ kind: "signed-out" });
    } catch {
      setState({ kind: "offline" });
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <main className="min-h-dvh bg-neutral-950 px-4 py-6 text-neutral-100">
      <p className="mx-auto mb-4 flex max-w-sm items-center gap-2 text-sm font-semibold text-neutral-300">
        <Logo className="size-5" />
        好了沒
      </p>
      {state.kind === "checking" && <p className="text-center text-neutral-400">載入中…</p>}
      {state.kind === "offline" && (
        <div className="mx-auto flex max-w-sm flex-col gap-4 text-center">
          <p role="alert" className="text-red-300">無法連線到伺服器。請改用喊號，並稍後再試。</p>
          <button onClick={check} className="min-h-12 rounded-xl border border-neutral-600">
            重試
          </button>
        </div>
      )}
      {state.kind === "signed-out" && (
        <SignInForm onSignedIn={(vendor) => setState({ kind: "signed-in", vendor })} />
      )}
      {state.kind === "signed-in" && (
        <div className="mx-auto flex max-w-sm flex-col gap-6">
          <header className="flex items-center justify-between gap-4">
            <h1 className="text-2xl font-bold">{state.vendor.display_name}</h1>
            <button
              onClick={signOut}
              disabled={signingOut}
              className="min-h-11 rounded-lg border border-neutral-600 px-4 disabled:opacity-60"
            >
              {signingOut ? "登出中…" : "登出"}
            </button>
          </header>
          <TicketPanel onSignedOut={signedOut} />
        </div>
      )}
    </main>
  );
}
