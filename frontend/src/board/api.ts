import { api } from "../api";

export type TicketState = "waiting" | "ready" | "collected" | "cancelled";

/** One Ticket on the Board. vendor_name is plain text: render it as text only. */
export type BoardTicket = {
  id: number;
  number: number;
  state: TicketState;
  vendor_id: number;
  vendor_name: string;
};

export type Board = { market_id: number; tickets: BoardTicket[] };

export type Claimed = { market_id: number; ticket_id: number };

export const boardApi = {
  /** The code goes in the body, never in an API URL, so it stays out of logs. */
  claim: (code: string) => api<Claimed>("/api/claims", { method: "POST", body: { code } }),
  board: (marketId: number) => api<Board>(`/api/markets/${marketId}/board`),
};

export const boardPath = (marketId: number) => `/board/${marketId}`;
