import { useEffect, useRef, useState } from "react";
import { ApiError } from "../api";
import { boardApi, boardPath } from "./api";
import Logo from "../Logo";

type State = { kind: "claiming" } | { kind: "failed"; message: string; retry: boolean };

function failure(error: unknown): State {
  if (error instanceof ApiError) {
    if (error.status === 0) return { kind: "failed", message: "無法連線到伺服器，請再試一次。", retry: true };
    if (error.code === "already_claimed")
      return { kind: "failed", message: "這張號碼牌已經被別人認領了。請向攤商確認。", retry: false };
    if (error.code === "ticket_closed")
      return { kind: "failed", message: "這張號碼牌已經取消了。請向攤商確認。", retry: false };
    if (error.status === 404)
      return { kind: "failed", message: "無法辨識這個 QR code。請向攤商確認。", retry: false };
    if (error.status === 429)
      return { kind: "failed", message: "嘗試太多次了，請稍等一下再掃描。", retry: true };
  }
  return { kind: "failed", message: "發生錯誤，請再試一次。", retry: true };
}

/** /claim/<code>: the URL in the Vendor's QR code. Claims the Ticket, then opens
 * the Board, replacing this URL so the one-time code leaves the history. */
export default function ClaimPage({ code }: { code: string }) {
  const [state, setState] = useState<State>({ kind: "claiming" });
  // StrictMode runs effects twice in dev; two parallel first Claims would make two Boards.
  const started = useRef(false);

  async function run() {
    setState({ kind: "claiming" });
    try {
      const claimed = await boardApi.claim(code);
      window.location.replace(boardPath(claimed.market_id));
    } catch (error) {
      setState(failure(error));
    }
  }

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    void run();
  }, []);

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 bg-neutral-950 p-6 text-center text-neutral-100">
      <h1 className="flex items-center gap-2 text-2xl font-bold">
        <Logo />
        好了沒
      </h1>
      {state.kind === "claiming" && <p className="text-neutral-300">正在認領號碼牌…</p>}
      {state.kind === "failed" && (
        <>
          <p role="alert" className="text-lg text-red-300">{state.message}</p>
          {state.retry && (
            <button onClick={run} className="min-h-12 rounded-xl border border-neutral-600 px-6">
              再試一次
            </button>
          )}
        </>
      )}
    </main>
  );
}
