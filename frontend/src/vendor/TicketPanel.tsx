import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../api";
import { ticketsApi, type IssuedTicket, type Move, type Ticket } from "./api";
import QrCode from "./QrCode";

type Issue =
  | { kind: "idle" }
  | { kind: "issuing" }
  | { kind: "issued"; ticket: IssuedTicket }
  | { kind: "failed"; message: string };

type List =
  | { kind: "loading" }
  | { kind: "loaded"; tickets: Ticket[] }
  | { kind: "failed"; message: string };

const STATE_LABEL: Record<Ticket["state"], string> = {
  waiting: "製作中",
  ready: "可取餐",
  collected: "已取餐",
  cancelled: "已取消",
};

const MOVE_LABEL: Record<Move, string> = {
  ready: "可取餐",
  collected: "已取餐",
  cancelled: "取消",
};

const MOVE_REFUSED: Record<Move, string> = {
  ready: "只有已被顧客認領、還在製作中的號碼牌才能標為可取餐。未認領的請喊號。",
  collected: "只有可取餐的號碼牌才能標為已取餐。",
  cancelled: "只有製作中或可取餐的號碼牌才能取消。",
};

/** The moves to offer for a Ticket in this state (the server has the last word). */
function movesFor(ticket: Ticket): Move[] {
  if (ticket.state === "waiting") return ["ready", "cancelled"];
  if (ticket.state === "ready") return ["collected", "cancelled"];
  return [];
}

type Moving =
  | { kind: "idle" }
  | { kind: "moving"; id: number }
  | { kind: "moved"; id: number; number: number; move: Move }
  | { kind: "refused"; id: number; number: number; message: string };

/** How often the live list refreshes on its own, so "已認領" never goes stale. */
const REFRESH_MS = 5000;
/** How long the "done" note stays after a move. */
const MOVED_MS = 2500;

const MOVED_LABEL: Record<Move, string> = {
  ready: "已標為可取餐",
  collected: "已標為已取餐",
  cancelled: "已取消",
};

function isConnectionError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 0;
}

const UNKNOWN_ERROR = "發生錯誤，請再試一次。";

/** A Chinese message for every error code this screen can get. The API's English
 * `message` is never shown; any other code gets UNKNOWN_ERROR. (`move_not_allowed`
 * is explained per move, in MOVE_REFUSED.) */
const ERROR_MESSAGE: Record<string, string> = {
  network_error: "無法連線到伺服器。請改用喊號，並稍後再試。",
  not_signed_in: "登入已過期，請重新登入。",
  numbers_exhausted: "999 個號碼都還在使用中，請先完成或取消一些號碼牌。",
  busy: "同時發號的人太多，請再試一次。",
  ticket_not_found: "找不到這張號碼牌，請重新整理清單。",
  not_your_ticket: "這張號碼牌屬於其他攤商。",
};

function failureMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 0) return ERROR_MESSAGE.network_error;
    return Object.hasOwn(ERROR_MESSAGE, error.code) ? ERROR_MESSAGE[error.code] : UNKNOWN_ERROR;
  }
  return UNKNOWN_ERROR;
}

/** Issue a Ticket with one tap, show its QR code and number, and the live list. */
export default function TicketPanel({ onSignedOut }: { onSignedOut: () => void }) {
  const [issue, setIssue] = useState<Issue>({ kind: "idle" });
  const [list, setList] = useState<List>({ kind: "loading" });
  const [moving, setMoving] = useState<Moving>({ kind: "idle" });
  // False while the server can't be reached (a failed refresh or the browser going
  // offline), even when the Vendor is not tapping anything.
  const [connected, setConnected] = useState(() => navigator.onLine);
  const movedTimer = useRef<number | undefined>(undefined);

  const handle = useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) onSignedOut();
      return failureMessage(error);
    },
    [onSignedOut],
  );

  const refresh = useCallback(async () => {
    try {
      const tickets = await ticketsApi.list();
      setConnected(true);
      setList({ kind: "loaded", tickets });
    } catch (error) {
      if (isConnectionError(error)) {
        // Keep the last list on screen; the connection notice says it may be stale.
        setConnected(false);
        setList((current) => (current.kind === "loaded" ? current : { kind: "failed", message: handle(error) }));
      } else {
        setList({ kind: "failed", message: handle(error) });
      }
    }
  }, [handle]);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), REFRESH_MS);
    const goneOffline = () => setConnected(false);
    const backOnline = () => void refresh();
    window.addEventListener("offline", goneOffline);
    window.addEventListener("online", backOnline);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("offline", goneOffline);
      window.removeEventListener("online", backOnline);
    };
  }, [refresh]);

  useEffect(() => () => window.clearTimeout(movedTimer.current), []);

  async function issueTicket() {
    setIssue({ kind: "issuing" });
    try {
      const ticket = await ticketsApi.issue();
      setIssue({ kind: "issued", ticket });
      void refresh();
    } catch (error) {
      if (isConnectionError(error)) setConnected(false);
      setIssue({ kind: "failed", message: handle(error) });
    }
  }

  async function moveTicket(ticket: Ticket, move: Move) {
    setMoving({ kind: "moving", id: ticket.id });
    try {
      await ticketsApi.move(ticket.id, move);
      setMoving({ kind: "moved", id: ticket.id, number: ticket.number, move });
      window.clearTimeout(movedTimer.current);
      movedTimer.current = window.setTimeout(
        () => setMoving((current) => (current.kind === "moved" ? { kind: "idle" } : current)),
        MOVED_MS,
      );
    } catch (error) {
      if (isConnectionError(error)) setConnected(false);
      const message =
        error instanceof ApiError && error.code === "move_not_allowed"
          ? MOVE_REFUSED[move]
          : handle(error);
      setMoving({ kind: "refused", id: ticket.id, number: ticket.number, message });
    }
    void refresh();
  }

  return (
    // pb-36 keeps the last Ticket clear of the bottom action bar.
    <div className="flex flex-col gap-6 pb-36">
      {!connected && (
        <p role="alert" className="sticky top-2 z-10 rounded-xl border border-red-400 bg-red-950 p-3 text-red-200">
          連線中斷：清單可能不是最新的，發號與變更也可能失敗。請改用喊號，連上後會自動更新。
        </p>
      )}

      {issue.kind === "failed" && (
        <p role="alert" className="rounded-xl border border-red-400 p-3 text-red-300">
          發號失敗：{issue.message}
        </p>
      )}

      {issue.kind === "issued" && (
        <section aria-live="polite" className="flex flex-col items-center gap-3">
          <p className="text-neutral-400">請顧客掃描 QR code</p>
          <p className="text-8xl font-black tabular-nums">{issue.ticket.number}</p>
          <QrCode
            value={new URL(issue.ticket.claim_url, window.location.origin).href}
            label={`${issue.ticket.number} 號的 QR code`}
          />
        </section>
      )}

      <section className="flex flex-col gap-3">
        <h2 className="text-xl font-bold">今天的號碼牌</h2>
        {list.kind === "loading" && <p className="text-neutral-400">載入中…</p>}
        {list.kind === "failed" && (
          <p role="alert" className="text-red-300">
            無法載入：{list.message}
          </p>
        )}
        {moving.kind === "refused" && (
          <p role="alert" className="rounded-xl border border-red-400 p-3 text-red-300">
            {moving.number} 號無法變更：{moving.message}
          </p>
        )}
        {moving.kind === "moved" && (
          <p role="status" className="rounded-xl border border-emerald-400 p-3 text-emerald-200">
            完成：{moving.number} 號{MOVED_LABEL[moving.move]}
          </p>
        )}
        {list.kind === "loaded" && list.tickets.length === 0 && (
          <p className="text-neutral-400">還沒有進行中的號碼牌。</p>
        )}
        {list.kind === "loaded" && list.tickets.length > 0 && (
          <ul className="flex flex-col gap-2">
            {list.tickets.map((ticket) => (
              <li
                key={ticket.id}
                className="flex flex-col gap-3 rounded-xl border border-neutral-700 px-4 py-3"
              >
                <span className="flex items-center justify-between">
                  <span className="text-3xl font-bold tabular-nums">{ticket.number}</span>
                  <span className="flex flex-col items-end text-sm">
                    <span>{STATE_LABEL[ticket.state]}</span>
                    <span className={ticket.claimed ? "text-emerald-300" : "text-amber-300"}>
                      {ticket.claimed ? "已認領" : "未認領（需喊號）"}
                    </span>
                  </span>
                </span>
                <span className="grid grid-cols-2 gap-2">
                  {movesFor(ticket).map((move) => (
                    <button
                      key={move}
                      onClick={() => moveTicket(ticket, move)}
                      disabled={moving.kind === "moving" && moving.id === ticket.id}
                      aria-label={`${ticket.number} 號${MOVE_LABEL[move]}`}
                      className={
                        "min-h-12 rounded-lg font-semibold disabled:opacity-60 " +
                        (move === "cancelled"
                          ? "border border-neutral-600 text-neutral-300"
                          : "bg-emerald-500 text-neutral-950 active:bg-emerald-400")
                      }
                    >
                      {MOVE_LABEL[move]}
                    </button>
                  ))}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* The main actions sit at the bottom, within thumb reach on a phone. */}
      <div className="fixed inset-x-0 bottom-0 z-20 border-t border-neutral-800 bg-neutral-950/95 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <div className="mx-auto flex max-w-sm items-stretch gap-3">
          <button
            onClick={refresh}
            aria-label="重新整理清單"
            className="min-h-20 w-20 shrink-0 rounded-2xl border border-neutral-600 text-sm"
          >
            重新整理
          </button>
          <button
            onClick={issueTicket}
            disabled={issue.kind === "issuing"}
            aria-label="發一張新號碼牌"
            className="min-h-20 flex-1 rounded-2xl bg-amber-400 text-6xl font-bold text-neutral-950 active:bg-amber-300 disabled:opacity-60"
          >
            {issue.kind === "issuing" ? <span className="text-2xl">發號中…</span> : "+"}
          </button>
        </div>
      </div>
    </div>
  );
}
