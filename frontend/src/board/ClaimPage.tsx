import { useEffect, useRef, useState } from "react";
import { ApiError, CONNECTION_ERROR_MESSAGE, isConnectionError } from "../api";
import { boardApi, boardPath } from "./api";
import Wordmark from "../Wordmark";

type State = { kind: "claiming" } | { kind: "failed"; message: string; retry: boolean };

type ClaimErrorCode = "already_claimed" | "ticket_closed" | "unknown_code" | "too_many_claims";

/** A Chinese message for every error code a Claim can get, and whether retrying can help.
 * The API's English `message` is never shown. */
const CLAIM_FAILURE: Record<ClaimErrorCode, { message: string; retry: boolean }> = {
  already_claimed: { message: "這張號碼牌已經被別人認領了。請向攤商確認。", retry: false },
  ticket_closed: { message: "這張號碼牌已經取消了。請向攤商確認。", retry: false },
  unknown_code: { message: "無法辨識這個 QR code。請向攤商確認。", retry: false },
  too_many_claims: { message: "嘗試太多次了，請稍等一下再掃描。", retry: true },
};

function failure(error: unknown): State {
  if (isConnectionError(error)) return { kind: "failed", message: CONNECTION_ERROR_MESSAGE, retry: true };
  if (error instanceof ApiError && Object.hasOwn(CLAIM_FAILURE, error.code))
    return { kind: "failed", ...CLAIM_FAILURE[error.code as ClaimErrorCode] };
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
      <Wordmark size="medium" />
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
