import type { BoardTicket } from "./api";

const STATE_LABEL: Record<BoardTicket["state"], string> = {
  waiting: "製作中",
  ready: "可取餐",
  collected: "已取餐",
  cancelled: "已取消",
};

const ORDER: Record<BoardTicket["state"], number> = { ready: 0, waiting: 1, collected: 2, cancelled: 3 };

/** Ready first, then Waiting; within a state, keep the server's order (newest first). */
function byState(tickets: BoardTicket[]): BoardTicket[] {
  return [...tickets].sort((a, b) => ORDER[a.state] - ORDER[b.state]);
}

/** The Board's Tickets, each always with its Vendor and number: Ready first, then
 * Waiting, with Collected and Cancelled collapsed below. Vendor names are
 * rendered as React text (escaped); no raw HTML. */
export default function TicketList({
  tickets,
  selectedVendorId = null,
  onSelect,
}: {
  tickets: BoardTicket[];
  /** The Vendor whose pin is highlighted on the Map; their Tickets show selected. */
  selectedVendorId?: number | null;
  /** Tapping a Ticket calls this with its Vendor, to highlight their pin. */
  onSelect?: (vendorId: number) => void;
}) {
  if (tickets.length === 0) return <p className="text-neutral-400">還沒有 Ticket。</p>;
  const sorted = byState(tickets);
  const live = sorted.filter((t) => t.state === "ready" || t.state === "waiting");
  const done = sorted.filter((t) => t.state === "collected" || t.state === "cancelled");
  const rows = (list: BoardTicket[]) => (
    <ul className="flex flex-col gap-3">
      {list.map((ticket) => (
        <TicketRow
          key={ticket.id}
          ticket={ticket}
          selected={ticket.vendor_id === selectedVendorId}
          onSelect={onSelect}
        />
      ))}
    </ul>
  );
  return (
    <div className="flex flex-col gap-3">
      {live.length > 0 ? rows(live) : <p className="text-neutral-400">沒有進行中的 Ticket。</p>}
      {done.length > 0 && (
        <details className="text-neutral-400">
          <summary className="min-h-11 cursor-pointer py-2">已取餐或已取消（{done.length}）</summary>
          <div className="pt-2 opacity-70">{rows(done)}</div>
        </details>
      )}
    </div>
  );
}

export function TicketRow({
  ticket,
  selected = false,
  onSelect,
}: {
  ticket: BoardTicket;
  selected?: boolean;
  onSelect?: (vendorId: number) => void;
}) {
  return (
    <li
      onClick={onSelect && (() => onSelect(ticket.vendor_id))}
      onKeyDown={
        onSelect &&
        ((e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onSelect(ticket.vendor_id);
          }
        })
      }
      role={onSelect ? "button" : undefined}
      tabIndex={onSelect ? 0 : undefined}
      aria-pressed={onSelect ? selected : undefined}
      className={`flex items-center justify-between gap-4 rounded-2xl border px-4 py-3 ${
        selected ? "border-amber-400" : ticket.state === "ready" ? "border-emerald-400" : "border-neutral-700"
      } ${ticket.state === "ready" ? "bg-emerald-950" : "bg-neutral-900"} ${onSelect ? "cursor-pointer" : ""}`}
    >
      <span className="flex min-w-0 flex-col">
        <span className="truncate text-lg font-semibold">{ticket.vendor_name}</span>
        <span
          className={ticket.state === "ready" ? "text-base font-bold text-emerald-300" : "text-sm text-neutral-400"}
        >
          {STATE_LABEL[ticket.state]}
        </span>
      </span>
      <span className="text-5xl font-black tabular-nums">{ticket.number}</span>
    </li>
  );
}
