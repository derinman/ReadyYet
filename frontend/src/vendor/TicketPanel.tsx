import { useCallback, useEffect, useState } from "react";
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
  waiting: "等待中",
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
  ready: "只有已被 Customer 認領、還在等待中的 Ticket 才能標為可取餐。未認領的請喊號。",
  collected: "只有可取餐的 Ticket 才能標為已取餐。",
  cancelled: "只有等待中或可取餐的 Ticket 才能取消。",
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
  | { kind: "refused"; id: number; number: number; message: string };

function failureMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 0) return "無法連線到伺服器。請改用喊號，並稍後再試。";
    if (error.code === "numbers_exhausted") return "999 個號碼都還在使用中，請先完成或取消一些 Ticket。";
    return error.message;
  }
  return "發生錯誤，請再試一次。";
}

/** Issue a Ticket with one tap, show its QR code and number, and the live list. */
export default function TicketPanel({ onSignedOut }: { onSignedOut: () => void }) {
  const [issue, setIssue] = useState<Issue>({ kind: "idle" });
  const [list, setList] = useState<List>({ kind: "loading" });
  const [moving, setMoving] = useState<Moving>({ kind: "idle" });

  const handle = useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) onSignedOut();
      return failureMessage(error);
    },
    [onSignedOut],
  );

  const refresh = useCallback(async () => {
    try {
      setList({ kind: "loaded", tickets: await ticketsApi.list() });
    } catch (error) {
      setList({ kind: "failed", message: handle(error) });
    }
  }, [handle]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function issueTicket() {
    setIssue({ kind: "issuing" });
    try {
      const ticket = await ticketsApi.issue();
      setIssue({ kind: "issued", ticket });
      void refresh();
    } catch (error) {
      setIssue({ kind: "failed", message: handle(error) });
    }
  }

  async function moveTicket(ticket: Ticket, move: Move) {
    setMoving({ kind: "moving", id: ticket.id });
    try {
      await ticketsApi.move(ticket.id, move);
      setMoving({ kind: "idle" });
    } catch (error) {
      const message =
        error instanceof ApiError && error.code === "move_not_allowed"
          ? MOVE_REFUSED[move]
          : handle(error);
      setMoving({ kind: "refused", id: ticket.id, number: ticket.number, message });
    }
    void refresh();
  }

  return (
    <div className="flex flex-col gap-6">
      <button
        onClick={issueTicket}
        disabled={issue.kind === "issuing"}
        aria-label="發一張新 Ticket"
        className="min-h-24 rounded-2xl bg-amber-400 text-6xl font-bold text-neutral-950 active:bg-amber-300 disabled:opacity-60"
      >
        {issue.kind === "issuing" ? <span className="text-2xl">發號中…</span> : "+"}
      </button>

      {issue.kind === "failed" && (
        <p role="alert" className="rounded-xl border border-red-400 p-3 text-red-300">
          發號失敗：{issue.message}
        </p>
      )}

      {issue.kind === "issued" && (
        <section aria-live="polite" className="flex flex-col items-center gap-3">
          <p className="text-neutral-400">請 Customer 掃描 QR code</p>
          <p className="text-8xl font-black tabular-nums">{issue.ticket.number}</p>
          <QrCode
            value={new URL(issue.ticket.claim_url, window.location.origin).href}
            label={`${issue.ticket.number} 號的 QR code`}
          />
        </section>
      )}

      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold">今天的 Ticket</h2>
          <button
            onClick={refresh}
            className="min-h-11 rounded-lg border border-neutral-600 px-4"
          >
            重新整理
          </button>
        </div>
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
        {list.kind === "loaded" && list.tickets.length === 0 && (
          <p className="text-neutral-400">還沒有進行中的 Ticket。</p>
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
    </div>
  );
}
