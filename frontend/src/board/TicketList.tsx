import type { BoardTicket } from "./api";

const STATE_LABEL: Record<BoardTicket["state"], string> = {
  waiting: "製作中",
  ready: "可取餐",
  collected: "已取餐",
  cancelled: "已取消",
};

/** The Board's Tickets, each always with its Vendor and number. Vendor names are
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
  return (
    <ul className="flex flex-col gap-3">
      {tickets.map((ticket) => (
        <TicketRow
          key={ticket.id}
          ticket={ticket}
          selected={ticket.vendor_id === selectedVendorId}
          onSelect={onSelect}
        />
      ))}
    </ul>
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
      className={`flex items-center justify-between gap-4 rounded-2xl border bg-neutral-900 px-4 py-3 ${
        selected ? "border-amber-400" : "border-neutral-700"
      } ${onSelect ? "cursor-pointer" : ""}`}
    >
      <span className="flex min-w-0 flex-col">
        <span className="truncate text-lg font-semibold">{ticket.vendor_name}</span>
        <span className="text-sm text-neutral-400">{STATE_LABEL[ticket.state]}</span>
      </span>
      <span className="text-5xl font-black tabular-nums">{ticket.number}</span>
    </li>
  );
}
