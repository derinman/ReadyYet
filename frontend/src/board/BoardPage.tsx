import { useState } from "react";
import BoardMap from "./BoardMap";
import OfflineNotice from "./OfflineNotice";
import TicketList from "./TicketList";
import { useBoard } from "./useBoard";

/** /board/<market_id>: this Customer's Tickets in the Market, refreshed every 5 s.
 * Layout: notice, Ticket list, then the Map; tapping a Ticket highlights its pin. */
export default function BoardPage({ marketId }: { marketId: number }) {
  const { board, updatedAt, offline, noBoard } = useBoard(marketId);
  const [highlightedVendorId, setHighlightedVendorId] = useState<number | null>(null);

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col gap-4 bg-neutral-950 px-4 py-6 text-neutral-100">
      <h1 className="text-2xl font-bold">我的 Ticket</h1>
      {offline && <OfflineNotice updatedAt={updatedAt} />}
      {noBoard && (
        <p className="text-neutral-300">這裡還沒有你的 Ticket。請掃描攤商的 QR code。</p>
      )}
      {!noBoard && !board && !offline && <p className="text-neutral-400">載入中…</p>}
      {!noBoard && board && (
        <TicketList
          tickets={board.tickets}
          selectedVendorId={highlightedVendorId}
          onSelect={setHighlightedVendorId}
        />
      )}
      {!noBoard && board && (
        <BoardMap
          picture={board.map.picture}
          pins={board.map.pins}
          highlightedVendorId={highlightedVendorId}
          onSelect={setHighlightedVendorId}
        />
      )}
    </main>
  );
}
